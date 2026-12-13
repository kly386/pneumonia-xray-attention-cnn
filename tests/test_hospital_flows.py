from __future__ import annotations

import time

import requests

from test_api_integration import (
    ApiTestCase,
    SAMPLE_IMAGE,
    auth_headers,
    login,
)


def _me(base_url: str, token: str) -> dict:
    response = requests.get(
        f"{base_url}/api/auth/me", headers=auth_headers(token), timeout=10
    )
    response.raise_for_status()
    return response.json()


class HospitalFlowCase(ApiTestCase):
    """医院业务红线与全链路回归的公共脚手架。

    每个测试类都会启动一个独立的临时 SQLite + 临时端口后端，
    不读写 `data/app.db`，避免影响演示数据和其他组员。
    """

    @classmethod
    def boot_server(cls) -> None:
        cls.start_server()
        cls.admin_token = login(cls.server.base_url, "admin")
        cls.doctor_token = login(cls.server.base_url, "doctor")
        cls.physician_token = login(cls.server.base_url, "physician")
        cls.technician_token = login(cls.server.base_url, "technician")
        cls.pharmacist_token = login(cls.server.base_url, "pharmacist")
        cls.cashier_token = login(cls.server.base_url, "cashier")
        cls.doctor = _me(cls.server.base_url, cls.doctor_token)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.stop()

    # ---- 业务构造helper ----

    def new_patient(self, name: str = "流程测试患者") -> dict:
        response = self.api(
            "post",
            "/api/patients",
            token=self.admin_token,
            json={"name_masked": name, "gender": "MALE"},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def new_registration(self, patient_id: int) -> dict:
        response = self.api(
            "post",
            "/api/registrations",
            token=self.doctor_token,
            json={"patient_id": patient_id, "doctor_id": self.doctor["id"]},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def pay_bill(self, bill_id: int) -> dict:
        response = self.api(
            "post",
            f"/api/bills/{bill_id}/pay",
            token=self.cashier_token,
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["bill"]

    def new_drug(self, *, stock: int, price: float = 12.5) -> dict:
        response = self.api(
            "post",
            "/api/drugs",
            token=self.admin_token,
            json={
                "name": f"测试药品-{int(time.time() * 1000)}",
                "spec": "10mg",
                "price": price,
                "stock": stock,
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def paid_in_progress_registration(self) -> dict:
        patient = self.new_patient()
        registration = self.new_registration(patient["id"])
        self.pay_bill(registration["bill_id"])
        checked_in = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assertEqual(checked_in.status_code, 200, checked_in.text)
        return checked_in.json()["registration"]


class RedLineTests(HospitalFlowCase):
    """业务红线：收费前置、幂等、库存、状态机与角色越权。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.boot_server()

    def test_check_in_requires_payment_then_blocks_repeat(self) -> None:
        patient = self.new_patient()
        registration = self.new_registration(patient["id"])
        self.assertEqual(registration["pay_status"], "UNPAID")

        blocked = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assert_error(blocked, 400, "PAYMENT_REQUIRED")

        self.pay_bill(registration["bill_id"])
        checked = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assertEqual(checked.status_code, 200, checked.text)
        self.assertEqual(checked.json()["registration"]["status"], "IN_PROGRESS")

        repeat = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assert_error(repeat, 400, "REGISTRATION_STATUS_INVALID")

    def test_bill_cannot_repeat_pay_or_change_after_paid(self) -> None:
        patient = self.new_patient()
        registration = self.new_registration(patient["id"])
        bill_id = registration["bill_id"]

        self.pay_bill(bill_id)

        repeat = self.api(
            "post", f"/api/bills/{bill_id}/pay", token=self.cashier_token
        )
        self.assert_error(repeat, 400, "BILL_ALREADY_PAID")

        update = self.api(
            "put", f"/api/bills/{bill_id}", token=self.admin_token, json={"amount": 1.0}
        )
        self.assert_error(update, 400, "BILL_ALREADY_PAID")

        delete = self.api("delete", f"/api/bills/{bill_id}", token=self.admin_token)
        self.assert_error(delete, 400, "BILL_ALREADY_PAID")

    def test_legacy_drug_dispense_is_disabled(self) -> None:
        drug = self.new_drug(stock=5)
        response = self.api(
            "post",
            f"/api/drugs/{drug['id']}/dispense",
            token=self.pharmacist_token,
        )
        self.assert_error(response, 400, "DISPENSE_REQUIRES_PRESCRIPTION")

    def test_prescription_rejects_insufficient_stock_on_order(self) -> None:
        registration = self.paid_in_progress_registration()
        drug = self.new_drug(stock=1)

        response = self.api(
            "post",
            f"/api/registrations/{registration['id']}/prescription",
            token=self.doctor_token,
            json={"drug_id": drug["id"], "quantity": 2},
        )
        self.assert_error(response, 400, "INSUFFICIENT_STOCK")

    def test_dispense_guards_stock_then_blocks_duplicate(self) -> None:
        registration = self.paid_in_progress_registration()
        drug = self.new_drug(stock=10, price=5.0)

        ordered = self.api(
            "post",
            f"/api/registrations/{registration['id']}/prescription",
            token=self.doctor_token,
            json={"drug_id": drug["id"], "quantity": 3},
        )
        self.assertEqual(ordered.status_code, 201, ordered.text)
        payload = ordered.json()

        lowered = self.api(
            "put", f"/api/drugs/{drug['id']}", token=self.admin_token, json={"stock": 1}
        )
        self.assertEqual(lowered.status_code, 200, lowered.text)

        self.pay_bill(payload["bill_id"])

        blocked = self.api(
            "post",
            f"/api/prescriptions/{payload['prescription_id']}/dispense",
            token=self.pharmacist_token,
        )
        self.assert_error(blocked, 400, "INSUFFICIENT_STOCK")

        restored = self.api(
            "put",
            f"/api/drugs/{drug['id']}",
            token=self.admin_token,
            json={"stock": 10},
        )
        self.assertEqual(restored.status_code, 200, restored.text)

        dispensed = self.api(
            "post",
            f"/api/prescriptions/{payload['prescription_id']}/dispense",
            token=self.pharmacist_token,
        )
        self.assertEqual(dispensed.status_code, 200, dispensed.text)
        self.assertEqual(dispensed.json()["prescription"]["status"], "DISPENSED")
        self.assertEqual(dispensed.json()["stock"], 7)

        repeat = self.api(
            "post",
            f"/api/prescriptions/{payload['prescription_id']}/dispense",
            token=self.pharmacist_token,
        )
        self.assert_error(repeat, 400, "PRESCRIPTION_ALREADY_DISPENSED")

    def test_registration_delete_and_record_state_guards(self) -> None:
        patient = self.new_patient()
        registration = self.new_registration(patient["id"])

        record_before = self.api(
            "post",
            f"/api/registrations/{registration['id']}/record",
            token=self.doctor_token,
            json={"diagnosis": "测试诊断"},
        )
        self.assert_error(record_before, 400, "VISIT_NOT_FOUND")

        self.pay_bill(registration["bill_id"])
        checked = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assertEqual(checked.status_code, 200, checked.text)

        delete_after = self.api(
            "delete",
            f"/api/registrations/{registration['id']}",
            token=self.admin_token,
        )
        self.assert_error(delete_after, 400, "REGISTRATION_HAS_VISIT")

    def test_rbac_matrix_blocks_wrong_roles(self) -> None:
        checks = [
            (self.cashier_token, "get", "/api/drugs"),
            (self.pharmacist_token, "get", "/api/visits"),
            (self.technician_token, "get", "/api/bills"),
            (self.doctor_token, "get", "/api/users"),
            (self.cashier_token, "get", "/api/prescriptions"),
            (self.doctor_token, "post", "/api/prescriptions/1/dispense"),
        ]
        for token, method, path in checks:
            with self.subTest(method=method, path=path):
                response = self.api(method, path, token=token)
                self.assert_error(response, 403, "FORBIDDEN")


class FullChainTests(HospitalFlowCase):
    """全链路回归：挂号 → 缴费 → 接诊 → 病历 → 检查 → 缴费 → AI → 处方 → 缴费 → 发药 → 完成。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.boot_server()

    def test_full_outpatient_chain(self) -> None:
        patient = self.new_patient("全链路患者")
        registration = self.new_registration(patient["id"])
        self.assertEqual(registration["status"], "WAITING")
        self.assertEqual(registration["pay_status"], "UNPAID")

        # 收费前置：未缴挂号费不可接诊
        blocked = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assert_error(blocked, 400, "PAYMENT_REQUIRED")

        # 缴费 → 接诊
        self.pay_bill(registration["bill_id"])
        checked = self.api(
            "post",
            f"/api/registrations/{registration['id']}/check-in",
            token=self.doctor_token,
        )
        self.assertEqual(checked.status_code, 200, checked.text)
        checked_reg = checked.json()["registration"]
        self.assertEqual(checked_reg["status"], "IN_PROGRESS")
        visit_id = checked_reg["visit_id"]
        self.assertIsNotNone(visit_id)

        # 书写病历
        record = self.api(
            "post",
            f"/api/registrations/{registration['id']}/record",
            token=self.doctor_token,
            json={"chief_complaint": "发热咳嗽 3 天", "diagnosis": "社区获得性肺炎?"},
        )
        self.assertEqual(record.status_code, 200, record.text)

        # 开检查 → 缴费 → 登记 → 上传 AI
        order_response = self.api(
            "post",
            "/api/exam-orders",
            token=self.doctor_token,
            json={
                "visit_id": visit_id,
                "exam_type": "IMAGE",
                "item": "胸部 X 光片（全链路）",
            },
        )
        self.assertEqual(order_response.status_code, 201, order_response.text)
        order = order_response.json()["order"]
        self.assertEqual(order["status"], "ORDERED")
        self.pay_bill(order["bill_id"])

        registered = self.api(
            "post",
            f"/api/studies/from-order/{order['id']}",
            token=self.technician_token,
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        study_id = registered.json()["study"]["id"]

        with SAMPLE_IMAGE.open("rb") as image:
            uploaded = self.api(
                "post",
                f"/api/studies/{study_id}/upload",
                token=self.technician_token,
                files={"file": (SAMPLE_IMAGE.name, image, "image/jpeg")},
            )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        uploaded_study = uploaded.json()["study"]
        self.assertEqual(uploaded_study["status"], "DONE")
        self.assertEqual(uploaded_study["report_status"], "DRAFT")
        self.assertIn(uploaded_study["ai"]["label"], {"NORMAL", "PNEUMONIA"})

        order_after = self.api(
            "get", f"/api/exam-orders/{order['id']}", token=self.doctor_token
        )
        self.assertEqual(order_after.status_code, 200, order_after.text)
        self.assertEqual(order_after.json()["status"], "EXECUTED")

        # 开处方 → 缴费 → 发药
        drug = self.new_drug(stock=10, price=8.0)
        prescription_response = self.api(
            "post",
            f"/api/registrations/{registration['id']}/prescription",
            token=self.doctor_token,
            json={
                "drug_id": drug["id"],
                "quantity": 2,
                "usage": "口服 每日两次",
            },
        )
        self.assertEqual(prescription_response.status_code, 201, prescription_response.text)
        prescription = prescription_response.json()
        self.pay_bill(prescription["bill_id"])

        dispensed = self.api(
            "post",
            f"/api/prescriptions/{prescription['prescription_id']}/dispense",
            token=self.pharmacist_token,
        )
        self.assertEqual(dispensed.status_code, 200, dispensed.text)
        self.assertEqual(dispensed.json()["prescription"]["status"], "DISPENSED")
        self.assertEqual(dispensed.json()["stock"], 8)

        # 完成就诊
        completed = self.api(
            "post",
            f"/api/registrations/{registration['id']}/complete",
            token=self.doctor_token,
        )
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(completed.json()["registration"]["status"], "DONE")


class LabReportStatsTests(HospitalFlowCase):
    """检验录入、报告发布与医院统计看板的末端联调回归。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.boot_server()

    def _lab_order(self) -> dict:
        registration = self.paid_in_progress_registration()
        response = self.api(
            "post",
            "/api/exam-orders",
            token=self.doctor_token,
            json={
                "visit_id": registration["visit_id"],
                "exam_type": "LAB",
                "item": f"LAB-{int(time.time() * 1000)}",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        order = response.json()["order"]
        self.assertEqual(order["status"], "ORDERED")
        self.assertIsNotNone(order["bill_id"])
        return order

    def _paid_lab_order(self) -> dict:
        order = self._lab_order()
        paid = self.pay_bill(order["bill_id"])
        order["pay_status"] = paid["pay_status"]
        return order

    def _record_lab_result(self, order: dict) -> dict:
        response = self.api(
            "post",
            "/api/lab-results",
            token=self.technician_token,
            json={
                "order_id": order["id"],
                "item": order["item"],
                "result": "WBC 6.2",
                "reference_range": "3.5-9.5",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["lab_result"]

    def _find_report(self, order_no: str) -> dict:
        response = self.api(
            "get",
            "/api/reports",
            token=self.doctor_token,
            params={"keyword": order_no, "page_size": 50},
        )
        self.assertEqual(response.status_code, 200, response.text)
        for item in response.json()["items"]:
            if item["order_no"] == order_no:
                return item
        self.fail(f"未找到订单 {order_no} 对应的报告")

    def test_lab_result_report_publish_and_guards(self) -> None:
        order = self._lab_order()
        pending_before = self.api(
            "get",
            "/api/lab-results/pending",
            token=self.technician_token,
            params={"keyword": order["order_no"], "page_size": 50},
        )
        self.assertEqual(pending_before.status_code, 200, pending_before.text)
        self.assertIn(
            order["id"],
            {item["id"] for item in pending_before.json()["items"]},
        )

        unpaid = self.api(
            "post",
            "/api/lab-results",
            token=self.technician_token,
            json={
                "order_id": order["id"],
                "item": order["item"],
                "result": "WBC 6.2",
            },
        )
        self.assert_error(unpaid, 400, "PAYMENT_REQUIRED")

        self.pay_bill(order["bill_id"])

        doctor_write = self.api(
            "post",
            "/api/lab-results",
            token=self.doctor_token,
            json={
                "order_id": order["id"],
                "item": order["item"],
                "result": "WBC 6.2",
            },
        )
        self.assert_error(doctor_write, 403, "FORBIDDEN")

        lab = self._record_lab_result(order)
        self.assertEqual(lab["order_status"], "EXECUTED")
        self.assertEqual(lab["report_status"], "DRAFT")
        self.assertIsNotNone(lab["report_id"])

        pending_after = self.api(
            "get",
            "/api/lab-results/pending",
            token=self.technician_token,
            params={"keyword": order["order_no"], "page_size": 50},
        )
        self.assertEqual(pending_after.status_code, 200, pending_after.text)
        self.assertNotIn(
            order["id"],
            {item["id"] for item in pending_after.json()["items"]},
        )

        duplicate = self.api(
            "post",
            "/api/lab-results",
            token=self.technician_token,
            json={"order_id": order["id"], "item": order["item"]},
        )
        self.assert_error(duplicate, 400, "LAB_RESULT_ALREADY_EXISTS")

        listed = self.api(
            "get",
            "/api/lab-results",
            token=self.technician_token,
            params={"keyword": order["order_no"], "page_size": 50},
        )
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertIn(
            lab["id"],
            {item["id"] for item in listed.json()["items"]},
        )

        report = self._find_report(order["order_no"])
        self.assertEqual(report["status"], "DRAFT")
        self.assertEqual(report["exam_type"], "LAB")
        self.assertIsNone(report["ai_label"])

        summary = self.api(
            "get", "/api/reports/summary", token=self.doctor_token
        )
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertGreaterEqual(summary.json()["total"], 1)
        self.assertGreaterEqual(summary.json()["draft"], 1)

        published = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.doctor_token,
            json={},
        )
        self.assertEqual(published.status_code, 200, published.text)
        published_report = published.json()["report"]
        self.assertEqual(published_report["status"], "PUBLISHED")
        self.assertEqual(published_report["order_status"], "REPORTED")
        self.assertIsNotNone(published_report["reviewed_by_name"])

        order_after = self.api(
            "get", f"/api/exam-orders/{order['id']}", token=self.doctor_token
        )
        self.assertEqual(order_after.status_code, 200, order_after.text)
        self.assertEqual(order_after.json()["status"], "REPORTED")

        lab_after = self.api(
            "get", f"/api/lab-results/{lab['id']}", token=self.doctor_token
        )
        self.assertEqual(lab_after.status_code, 200, lab_after.text)
        self.assertEqual(lab_after.json()["report_status"], "PUBLISHED")

        blocked_update = self.api(
            "put",
            f"/api/lab-results/{lab['id']}",
            token=self.technician_token,
            json={"result": "WBC 7.0"},
        )
        self.assert_error(blocked_update, 400, "REPORT_ALREADY_PUBLISHED")

        blocked_delete = self.api(
            "delete",
            f"/api/lab-results/{lab['id']}",
            token=self.technician_token,
        )
        self.assert_error(blocked_delete, 400, "REPORT_ALREADY_PUBLISHED")

        republish = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.doctor_token,
            json={},
        )
        self.assert_error(republish, 400, "REPORT_ALREADY_PUBLISHED")

    def test_report_center_roles_and_publish_requires_conclusion(self) -> None:
        order = self._paid_lab_order()
        self._record_lab_result(order)
        report = self._find_report(order["order_no"])

        tech_view = self.api(
            "get", f"/api/reports/{report['id']}", token=self.technician_token
        )
        self.assertEqual(tech_view.status_code, 200, tech_view.text)

        tech_update = self.api(
            "put",
            f"/api/reports/{report['id']}",
            token=self.technician_token,
            json={"conclusion": "technician should not write"},
        )
        self.assert_error(tech_update, 403, "FORBIDDEN")

        tech_publish = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.technician_token,
            json={},
        )
        self.assert_error(tech_publish, 403, "FORBIDDEN")

        cleared = self.api(
            "put",
            f"/api/reports/{report['id']}",
            token=self.doctor_token,
            json={"conclusion": ""},
        )
        self.assertEqual(cleared.status_code, 200, cleared.text)
        self.assertEqual(cleared.json()["report"]["conclusion"], "")

        blocked = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.doctor_token,
            json={},
        )
        self.assert_error(blocked, 400, "REPORT_CONCLUSION_REQUIRED")

        restored = self.api(
            "put",
            f"/api/reports/{report['id']}",
            token=self.doctor_token,
            json={
                "doctor_label": "NORMAL",
                "conclusion": "复核结论：检验结果未见明显异常。",
            },
        )
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()["report"]["doctor_label"], "NORMAL")

        published = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.doctor_token,
            json={},
        )
        self.assertEqual(published.status_code, 200, published.text)
        self.assertEqual(published.json()["report"]["status"], "PUBLISHED")

    def test_hospital_stats_admin_only_and_shape(self) -> None:
        order = self._paid_lab_order()
        self._record_lab_result(order)
        report = self._find_report(order["order_no"])
        published = self.api(
            "post",
            f"/api/reports/{report['id']}/publish",
            token=self.doctor_token,
            json={},
        )
        self.assertEqual(published.status_code, 200, published.text)

        for token in (
            self.doctor_token,
            self.technician_token,
            self.cashier_token,
        ):
            response = self.api("get", "/api/stats/hospital", token=token)
            self.assert_error(response, 403, "FORBIDDEN")

        response = self.api(
            "get", "/api/stats/hospital", token=self.admin_token
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        for key in (
            "generated_at",
            "outpatient",
            "workload",
            "revenue",
            "exams",
            "ai",
            "reports",
            "trend",
        ):
            self.assertIn(key, body)

        self.assertGreaterEqual(body["outpatient"]["total"], 1)
        self.assertGreaterEqual(body["exams"]["lab_results"], 1)
        self.assertGreaterEqual(body["reports"]["published"], 1)
        self.assertTrue(
            any(item["lab_results"] >= 1 for item in body["workload"])
        )
        self.assertEqual(len(body["trend"]), 7)
        self.assertGreater(body["revenue"]["paid_amount"], 0.0)
        exam_bucket = next(
            item
            for item in body["revenue"]["by_type"]
            if item["item_type"] == "EXAM"
        )
        self.assertGreaterEqual(exam_bucket["paid"], float(order["amount"]))
        self.assertGreaterEqual(body["ai"]["adoption_rate"], 0.0)
        self.assertLessEqual(body["ai"]["adoption_rate"], 1.0)
