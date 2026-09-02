import base64
import io
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app


def test_inspect_and_validate_csv_file() -> None:
    with TestClient(app) as client:
        # Create sample CSV with arbitrary column name "Sales Notes"
        csv_data = (
            "Agent,Sales Notes,Stage\n"
            "John,Customer confirmed the ERP requirement and requested a product demo next Tuesday.,Proposal\n"
            "Jane,Customer interested.,Discovery\n"
            "Alex,----,Lead\n"
            "Bob,Need to follow up,Lead\n"
        )
        files = {"file": ("test_remarks.csv", csv_data.encode("utf-8"), "text/csv")}

        # 1. Test inspect endpoint
        inspect_res = client.post("/api/v1/validate/file/inspect", files=files)
        assert inspect_res.status_code == 200
        inspect_payload = inspect_res.json()
        assert inspect_payload["row_count"] == 4
        assert "Sales Notes" in inspect_payload["columns"]
        assert inspect_payload["detected_column"] == "Sales Notes"

        # 2. Test validate file endpoint
        files = {"file": ("test_remarks.csv", csv_data.encode("utf-8"), "text/csv")}
        data = {"column_name": "Sales Notes", "output_format": "csv"}
        val_res = client.post("/api/v1/validate/file", files=files, data=data)
        assert val_res.status_code == 200
        val_payload = val_res.json()

        assert val_payload["status"] == "success"
        assert val_payload["row_count"] == 4
        assert val_payload["target_column"] == "Sales Notes"
        assert val_payload["valid_count"] + val_payload["needs_improvement_count"] + val_payload["invalid_count"] == 4

        # Verify decoded output CSV contains "Validation Result", "Confidence", "Suggestion 1", "Suggestion 2" and NO "Reason"
        file_bytes = base64.b64decode(val_payload["file_base64"])
        out_df = pd.read_csv(io.BytesIO(file_bytes))
        assert "Validation Result" in out_df.columns
        assert "Confidence" in out_df.columns
        assert "Suggestion 1" in out_df.columns
        assert "Suggestion 2" in out_df.columns
        assert "Reason" not in out_df.columns
        assert len(out_df) == 4
        # Verify valid values
        assert set(out_df["Validation Result"]).issubset({"Valid", "Needs Improvement", "Invalid"})


def test_validate_excel_file() -> None:
    with TestClient(app) as client:
        # Create in-memory Excel file with arbitrary column name "Remarks_Text"
        df = pd.DataFrame({
            "ID": [101, 102, 103],
            "Remarks_Text": [
                "Customer confirmed budget availability and asked us to schedule the next commercial discussion.",
                "Discussed pricing with client.",
                "asdfgh",
            ],
            "Owner": ["Alice", "Bob", "Charlie"],
        })
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False)
        buf.seek(0)

        files = {"file": ("bulk_test.xlsx", buf.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        data = {"column_name": "Remarks_Text", "output_format": "xlsx"}

        res = client.post("/api/v1/validate/file", files=files, data=data)
        assert res.status_code == 200
        payload = res.json()

        assert payload["row_count"] == 3
        assert payload["valid_count"] + payload["needs_improvement_count"] + payload["invalid_count"] == 3
        assert payload["invalid_count"] >= 1  # asdfgh is invalid

        # Check excel output decode
        out_bytes = base64.b64decode(payload["file_base64"])
        out_df = pd.read_excel(io.BytesIO(out_bytes))
        assert "Validation Result" in out_df.columns
        assert "Confidence" in out_df.columns
        assert "Suggestion 1" in out_df.columns
        assert "Suggestion 2" in out_df.columns
        assert "Reason" not in out_df.columns
        assert len(out_df) == 3
        assert set(out_df["Validation Result"]).issubset({"Valid", "Needs Improvement", "Invalid"})
