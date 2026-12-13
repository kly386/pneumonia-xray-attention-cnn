from __future__ import annotations

import base64
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


def _resolve_python() -> Path:
    """优先使用 .venv，其次兼容旧的 .backend-venv 环境。"""

    for candidate in (
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".backend-venv" / "python.exe",
        ROOT / ".backend-venv" / "Scripts" / "python.exe",
    ):
        if candidate.exists():
            return candidate
    raise RuntimeError(
        "未找到 Python 环境，请创建 .venv 或 .backend-venv 并安装 requirements.txt"
    )


PYTHON = _resolve_python()
SAMPLE_IMAGE = (
    ROOT / "data" / "raw" / "chest_xray" / "test" / "NORMAL" / "IM-0001-0001.jpeg"
)
UPLOAD_HEATMAP_DIR = ROOT / "src" / "backend" / "uploads" / "heatmaps"
UPLOAD_ORIGINAL_DIR = ROOT / "src" / "backend" / "uploads" / "originals"
DEMO_PASSWORD = "123456"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class BackendServer:
    def __init__(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="pneumonia-api-test-")
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.log_path = Path(self.temp_dir.name) / "server.log"
        self.log_handle = None
        self.proc = None
        self.upload_snapshot = {
            directory: set(directory.glob("*"))
            for directory in (UPLOAD_HEATMAP_DIR, UPLOAD_ORIGINAL_DIR)
        }

    @property
    def env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "DATABASE_URL": f"sqlite:///{self.db_path.as_posix()}",
                "DATA_MODE": "demo",
                "PYTHONPATH": str(ROOT),
                "PYTHONUNBUFFERED": "1",
                "PYTHONIOENCODING": "utf-8",
            }
        )
        return env

    def _run(self, args: list[str]) -> None:
        result = subprocess.run(
            args,
            cwd=ROOT,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Command failed ({result.returncode}): {' '.join(args)}\n{result.stdout}"
            )

    def _log_tail(self) -> str:
        if not self.log_path.exists():
            return ""
        return self.log_path.read_text(encoding="utf-8", errors="replace")[-4000:]

    def start(self) -> None:
        self._run([str(PYTHON), "-m", "src.backend.seed_demo"])
        self.log_handle = self.log_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [
                str(PYTHON),
                "-m",
                "uvicorn",
                "src.backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--log-level",
                "warning",
            ],
            cwd=ROOT,
            env=self.env,
            stdout=self.log_handle,
            stderr=subprocess.STDOUT,
        )

        deadline = time.time() + 120
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"Backend exited during startup:\n{self._log_tail()}"
                )
            try:
                response = requests.get(f"{self.base_url}/api/health", timeout=2)
                if response.status_code == 200:
                    return
            except requests.RequestException:
                pass
            time.sleep(0.4)

        raise RuntimeError(f"Backend startup timed out:\n{self._log_tail()}")

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if self.log_handle is not None:
            self.log_handle.close()
        self._cleanup_uploads()
        # Windows 上 SQLite 句柄可能在进程退出后短暂占用，重试后再兜底清理
        for attempt in range(5):
            try:
                self.temp_dir.cleanup()
                break
            except PermissionError:
                if attempt == 4:
                    shutil.rmtree(self.temp_dir.name, ignore_errors=True)
                else:
                    time.sleep(0.4)

    def _cleanup_uploads(self) -> None:
        for directory, before in self.upload_snapshot.items():
            if not directory.exists():
                continue
            for path in directory.glob("*"):
                if path not in before:
                    path.unlink(missing_ok=True)


def login(base_url: str, username: str, password: str = DEMO_PASSWORD) -> str:
    captcha_response = requests.get(f"{base_url}/api/auth/captcha", timeout=10)
    captcha_response.raise_for_status()
    captcha = captcha_response.json()
    encoded = captcha["image"].split(",", 1)[1]
    svg = base64.b64decode(encoded).decode("utf-8")
    code = "".join(re.findall(r">([A-Z2-9])</text>", svg))
    if len(code) != 4:
        raise AssertionError(f"无法解析验证码: {svg}")

    response = requests.post(
        f"{base_url}/api/auth/login",
        json={
            "username": username,
            "password": password,
            "captcha_id": captcha["captcha_id"],
            "captcha_code": code,
        },
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class ApiTestCase(unittest.TestCase):
    server: BackendServer

    @classmethod
    def start_server(cls) -> None:
        cls.server = BackendServer()
        try:
            cls.server.start()
        except Exception:
            cls.server.stop()
            raise

    def api(self, method: str, path: str, token: str | None = None, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        if token:
            headers.update(auth_headers(token))
        return requests.request(
            method,
            f"{self.server.base_url}{path}",
            headers=headers,
            timeout=120,
            **kwargs,
        )

    def create_exam_order(
        self,
        token: str,
        *,
        exam_type: str = "IMAGE",
        item: str | None = None,
    ) -> dict:
        visits = self.api(
            "get",
            "/api/visits",
            token=token,
            params={"status": "IN_PROGRESS", "page_size": 1},
        )
        self.assertEqual(visits.status_code, 200, visits.text)
        items = visits.json()["items"]
        self.assertTrue(items, "种子数据缺少进行中的就诊记录")

        response = self.api(
            "post",
            "/api/exam-orders",
            token=token,
            json={
                "visit_id": items[0]["id"],
                "exam_type": exam_type,
                "item": item
                or (
                    "胸部 X 光片（集成测试）"
                    if exam_type == "IMAGE"
                    else "血常规（集成测试）"
                ),
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        order = response.json()["order"]
        self.assertTrue(order.get("bill_id"))
        return order

    def create_image_order(self, token: str) -> dict:
        return self.create_exam_order(token, exam_type="IMAGE")

    def create_paid_image_order(self, token: str) -> dict:
        order = self.create_image_order(token)
        paid = self.api(
            "post",
            f"/api/bills/{order['bill_id']}/pay",
            token=self.cashier_token,
        )
        self.assertEqual(paid.status_code, 200, paid.text)
        order["pay_status"] = paid.json()["bill"]["pay_status"]
        return order

    def assert_error(self, response, status_code: int, code: str) -> None:
        self.assertEqual(response.status_code, status_code, response.text)
        self.assertEqual(response.json().get("code"), code, response.text)


class StudiesApiTests(ApiTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.start_server()
        cls.admin_token = login(cls.server.base_url, "admin")
        cls.technician_token = login(cls.server.base_url, "technician")
        cls.physician_token = login(cls.server.base_url, "physician")
        cls.cashier_token = login(cls.server.base_url, "cashier")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.stop()

    def test_system_config_reports_demo_mode(self) -> None:
        response = self.api("get", "/api/system/config", token=self.admin_token)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["data_mode"], "demo")
        self.assertNotIn("study_require_payment", body)

    def test_register_and_upload_flow_with_ai_result(self) -> None:
        order = self.create_paid_image_order(self.admin_token)
        self.assertEqual(order["pay_status"], "PAID")

        registered = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        study = registered.json()["study"]
        self.assertEqual(study["order_id"], order["id"])
        self.assertEqual(study["status"], "PENDING")
        self.assertIsNone(study["ai"])

        duplicate = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assert_error(duplicate, 400, "STUDY_ALREADY_REGISTERED")
        self.assertEqual(
            duplicate.json()["details"]["study_id"],
            study["id"],
        )

        listed = self.api(
            "get",
            "/api/studies",
            token=self.technician_token,
            params={"order_id": order["id"]},
        )
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(listed.json()["total"], 1)
        self.assertEqual(listed.json()["items"][0]["id"], study["id"])

        with SAMPLE_IMAGE.open("rb") as image:
            uploaded = self.api(
                "post",
                f"/api/studies/{study['id']}/upload",
                token=self.technician_token,
                files={"file": (SAMPLE_IMAGE.name, image, "image/jpeg")},
            )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        payload = uploaded.json()
        completed = payload["study"]
        self.assertEqual(completed["status"], "DONE")
        self.assertIsNotNone(completed["ai"])
        self.assertIn(completed["ai"]["label"], {"NORMAL", "PNEUMONIA"})
        self.assertEqual(completed["ai"]["label"], payload["prediction"]["label"])
        self.assertEqual(completed["report_status"], "DRAFT")
        self.assertIsNotNone(completed["report_id"])
        self.assertTrue(completed["ai"]["heatmap_url"].startswith("/api/files/heatmaps"))
        self.assertTrue(completed["ai"]["original_url"].startswith("/api/files/originals"))
        self.assertGreaterEqual(payload["prediction"]["probs"]["PNEUMONIA"], 0)
        self.assertLessEqual(payload["prediction"]["probs"]["PNEUMONIA"], 1)

        order_after = self.api(
            "get",
            f"/api/exam-orders/{order['id']}",
            token=self.admin_token,
        )
        self.assertEqual(order_after.status_code, 200, order_after.text)
        self.assertEqual(order_after.json()["status"], "EXECUTED")

        detail = self.api(
            "get",
            f"/api/studies/{study['id']}",
            token=self.technician_token,
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["status"], "DONE")
        self.assertEqual(
            detail.json()["ai"]["threshold"],
            payload["prediction"]["threshold"],
        )

        with SAMPLE_IMAGE.open("rb") as image:
            duplicate_upload = self.api(
                "post",
                f"/api/studies/{study['id']}/upload",
                token=self.technician_token,
                files={"file": (SAMPLE_IMAGE.name, image, "image/jpeg")},
            )
        self.assert_error(duplicate_upload, 400, "STUDY_ALREADY_DONE")

        after_upload_register = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assert_error(after_upload_register, 400, "EXAM_ORDER_STATUS_INVALID")

    def test_doctor_is_read_only_and_only_sees_own_studies(self) -> None:
        order = self.create_paid_image_order(self.admin_token)
        registered = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        study_id = registered.json()["study"]["id"]

        forbidden = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.physician_token,
        )
        self.assert_error(forbidden, 403, "FORBIDDEN")

        with SAMPLE_IMAGE.open("rb") as image:
            forbidden_upload = self.api(
                "post",
                f"/api/studies/{study_id}/upload",
                token=self.physician_token,
                files={"file": (SAMPLE_IMAGE.name, image, "image/jpeg")},
            )
        self.assert_error(forbidden_upload, 403, "FORBIDDEN")

        own_list = self.api("get", "/api/studies", token=self.physician_token)
        self.assertEqual(own_list.status_code, 200, own_list.text)
        self.assertNotIn(
            study_id,
            [item["id"] for item in own_list.json()["items"]],
        )

        forbidden_detail = self.api(
            "get",
            f"/api/studies/{study_id}",
            token=self.physician_token,
        )
        self.assert_error(forbidden_detail, 403, "FORBIDDEN")

    def test_cashier_cannot_access_studies(self) -> None:
        response = self.api("get", "/api/studies", token=self.cashier_token)
        self.assert_error(response, 403, "FORBIDDEN")

    def test_technician_sees_pending_image_orders(self) -> None:
        order = self.create_image_order(self.admin_token)
        response = self.api(
            "get",
            "/api/exam-orders",
            token=self.technician_token,
            params={"exam_type": "IMAGE", "status": "ORDERED", "page_size": 50},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(order["id"], [item["id"] for item in response.json()["items"]])

    def test_register_rejects_lab_and_non_ordered_orders(self) -> None:
        lab_order = self.create_exam_order(self.admin_token, exam_type="LAB")
        lab_response = self.api(
            "post",
            f"/api/studies/from-order/{lab_order['id']}",
            token=self.technician_token,
        )
        self.assert_error(lab_response, 400, "EXAM_TYPE_INVALID")

        reported = self.api(
            "get",
            "/api/exam-orders",
            token=self.admin_token,
            params={"exam_type": "IMAGE", "status": "REPORTED", "page_size": 1},
        )
        self.assertEqual(reported.status_code, 200, reported.text)
        reported_items = reported.json()["items"]
        self.assertTrue(reported_items, "种子数据缺少已完成影像申请")
        reported_response = self.api(
            "post",
            f"/api/studies/from-order/{reported_items[0]['id']}",
            token=self.technician_token,
        )
        self.assert_error(reported_response, 400, "EXAM_ORDER_STATUS_INVALID")

    def test_missing_study_and_order_return_not_found(self) -> None:
        detail = self.api("get", "/api/studies/999999", token=self.technician_token)
        self.assert_error(detail, 404, "NOT_FOUND")

        register = self.api(
            "post",
            "/api/studies/from-order/999999",
            token=self.technician_token,
        )
        self.assert_error(register, 404, "NOT_FOUND")

    def test_upload_rejects_invalid_files_without_changing_study(self) -> None:
        order = self.create_paid_image_order(self.admin_token)
        registered = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        study_id = registered.json()["study"]["id"]

        wrong_type = self.api(
            "post",
            f"/api/studies/{study_id}/upload",
            token=self.technician_token,
            files={"file": ("report.txt", b"not an image", "text/plain")},
        )
        self.assert_error(wrong_type, 400, "INVALID_FILE_TYPE")

        wrong_content = self.api(
            "post",
            f"/api/studies/{study_id}/upload",
            token=self.technician_token,
            files={"file": ("fake.jpeg", b"not a jpeg", "image/jpeg")},
        )
        self.assert_error(wrong_content, 400, "INVALID_FILE_CONTENT")

        empty_file = self.api(
            "post",
            f"/api/studies/{study_id}/upload",
            token=self.technician_token,
            files={"file": ("empty.jpeg", b"", "image/jpeg")},
        )
        self.assert_error(empty_file, 400, "INVALID_FILE_CONTENT")

        detail = self.api(
            "get",
            f"/api/studies/{study_id}",
            token=self.technician_token,
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["status"], "PENDING")
        self.assertIsNone(detail.json()["ai"])

    def test_technician_cannot_create_exam_order(self) -> None:
        response = self.api(
            "post",
            "/api/exam-orders",
            token=self.technician_token,
            json={
                "visit_id": 1,
                "exam_type": "IMAGE",
                "item": "技师越权开单",
            },
        )
        self.assert_error(response, 403, "FORBIDDEN")

    def test_study_status_and_keyword_filters(self) -> None:
        done = self.api(
            "get",
            "/api/studies",
            token=self.technician_token,
            params={"status": "DONE", "page_size": 50},
        )
        self.assertEqual(done.status_code, 200, done.text)
        done_items = done.json()["items"]
        self.assertTrue(done_items, "种子数据缺少已完成检查")
        self.assertTrue(all(item["status"] == "DONE" for item in done_items))

        order_no = done_items[0]["order_no"]
        keyword = self.api(
            "get",
            "/api/studies",
            token=self.technician_token,
            params={"keyword": order_no, "page_size": 50},
        )
        self.assertEqual(keyword.status_code, 200, keyword.text)
        self.assertGreaterEqual(keyword.json()["total"], 1)
        self.assertTrue(
            any(item["order_no"] == order_no for item in keyword.json()["items"])
        )


    def test_unpaid_order_is_blocked_until_paid(self) -> None:
        order = self.create_image_order(self.admin_token)
        self.assertEqual(order["pay_status"], "UNPAID")

        blocked = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assert_error(blocked, 400, "PAYMENT_REQUIRED")
        self.assertEqual(blocked.json()["details"]["item_id"], order["id"])

        paid = self.api(
            "post",
            f"/api/bills/{order['bill_id']}/pay",
            token=self.cashier_token,
        )
        self.assertEqual(paid.status_code, 200, paid.text)
        self.assertEqual(paid.json()["bill"]["pay_status"], "PAID")

        registered = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        study = registered.json()["study"]
        self.assertEqual(study["pay_status"], "PAID")

        with SAMPLE_IMAGE.open("rb") as image:
            uploaded = self.api(
                "post",
                f"/api/studies/{study['id']}/upload",
                token=self.technician_token,
                files={"file": (SAMPLE_IMAGE.name, image, "image/jpeg")},
            )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        self.assertEqual(uploaded.json()["study"]["status"], "DONE")


if __name__ == "__main__":
    unittest.main()
