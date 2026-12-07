import csv
import io
import os
import re
from datetime import datetime
from typing import Any, Dict, List


CANONICAL_COLUMNS: List[str] = [
    "JobID",
    "User Name",
    "Domain Name",
    "Document Name",
    "Date Time",
    "Type",
    "Department Number",
    "Pages",
    "Size",
    "Status",
    "Sets",
    "PIN",
    "Project Code",
]

COLUMN_ALIASES: Dict[str, List[str]] = {
    "JobID": ["jobid", "job_id", "job id"],
    "User Name": ["username", "user_name", "user name", "user"],
    "Domain Name": ["domainname", "domain_name", "domain name", "domain"],
    "Document Name": ["documentname", "document_name", "document name", "document"],
    "Date Time": ["datetime", "date_time", "date time", "date and time", "timestamp"],
    "Type": ["type", "jobtype", "job_type", "job type"],
    "Department Number": [
        "departmentnumber",
        "department_number",
        "department number",
        "deptno",
        "dept_no",
        "department",
    ],
    "Pages": ["pages", "numberofpages", "number_of_pages", "number of pages", "pagecount"],
    "Size": ["size", "papersize", "paper_size", "paper size"],
    "Status": ["status", "jobstatus", "job_status", "job status"],
    "Sets": ["sets", "numberofsets", "number_of_sets", "number of sets"],
    "PIN": ["pin", "userpin", "user_pin"],
    "Project Code": ["projectcode", "project_code", "project code", "project"],
}


def _norm_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (name or "").strip().lower())


def _clean_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in {"nan", "none", "null", "<na>"}:
        return ""
    return text


def _extract_iso_date(dt_text: str) -> str:
    if not dt_text:
        return ""
    iso_match = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", dt_text)
    if iso_match:
        y, m, d = iso_match.groups()
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"

    dmy_match = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", dt_text)
    if dmy_match:
        p1, p2, y = dmy_match.groups()
        n1, n2 = int(p1), int(p2)
        if n2 > 12 and 1 <= n1 <= 12:
            month, day = n1, n2
        else:
            month, day = n2, n1
        return f"{int(y):04d}-{month:02d}-{day:02d}"

    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
    ):
        try:
            dt_obj = datetime.strptime(dt_text[:19], fmt)
            return dt_obj.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def _to_int(value: str, default: int = 0) -> int:
    digits = re.sub(r"\D+", "", value or "")
    return int(digits) if digits else default


def _normalize_size(raw_size: str) -> str:
    cleaned = _clean_cell(raw_size)
    if not cleaned:
        return ""
    upper = re.sub(r"\s+", "", cleaned.upper())
    mapping = {
        "A4": "A4",
        "A3": "A3",
        "A5-R": "A5-R",
        "A5R": "A5-R",
        "A4-R": "A4-R",
        "A4R": "A4-R",
        "LETTER": "Letter",
        "B5": "B5",
        "LEGAL": "Legal",
    }
    if upper in mapping:
        return mapping[upper]
    if upper.startswith("A4("):
        return "A4"
    if upper.startswith("A3("):
        return "A3"
    return cleaned


def parse_topaccess_csv(raw_bytes: bytes) -> Dict[str, Any]:
    if not raw_bytes:
        raise ValueError("Uploaded CSV file is empty.")

    text = raw_bytes.decode("utf-8-sig", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("CSV header row could not be detected.")

    alias_lookup: Dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            alias_lookup[_norm_key(alias)] = canonical

    records: List[Dict[str, Any]] = []
    users_set = set()
    types_set = set()
    statuses_set = set()
    sizes_set = set()
    iso_dates: List[str] = []

    total_pages = 0
    total_sets = 0

    for raw_row in reader:
        if not raw_row:
            continue

        mapped_row: Dict[str, str] = {col: "" for col in CANONICAL_COLUMNS}
        extra_cols: Dict[str, str] = {}

        for raw_col, raw_val in raw_row.items():
            if raw_col is None:
                continue
            col_clean = raw_col.strip()
            val_clean = _clean_cell(raw_val)
            canonical = alias_lookup.get(_norm_key(col_clean))
            if canonical:
                if not mapped_row[canonical] and val_clean:
                    mapped_row[canonical] = val_clean
            elif col_clean:
                extra_cols[col_clean] = val_clean

        if not any(mapped_row.values()) and not any(extra_cols.values()):
            continue

        norm_sz = _normalize_size(mapped_row["Size"])
        if norm_sz:
            mapped_row["Size"] = norm_sz

        iso_date = _extract_iso_date(mapped_row["Date Time"])
        pages_num = _to_int(mapped_row["Pages"], 0)
        sets_num = _to_int(mapped_row["Sets"], 0)

        total_pages += pages_num
        total_sets += sets_num

        if mapped_row["User Name"]:
            users_set.add(mapped_row["User Name"])
        if mapped_row["Type"]:
            types_set.add(mapped_row["Type"])
        if mapped_row["Status"]:
            statuses_set.add(mapped_row["Status"])
        if mapped_row["Size"]:
            sizes_set.add(mapped_row["Size"])
        if iso_date:
            iso_dates.append(iso_date)

        record_obj: Dict[str, Any] = {**mapped_row, **extra_cols}
        record_obj["_iso_date"] = iso_date
        record_obj["_pages_num"] = pages_num
        record_obj["_sets_num"] = sets_num
        records.append(record_obj)

    job_count = len(records)
    avg_pages = round(total_pages / job_count, 2) if job_count > 0 else 0.0
    iso_dates_sorted = sorted(iso_dates)

    return {
        "columns": CANONICAL_COLUMNS,
        "records": records,
        "summary": {
            "total_jobs": job_count,
            "total_pages": total_pages,
            "total_sets": total_sets,
            "unique_users": len(users_set),
            "avg_pages_per_job": avg_pages,
            "min_date": iso_dates_sorted[0] if iso_dates_sorted else "",
            "max_date": iso_dates_sorted[-1] if iso_dates_sorted else "",
        },
        "filters": {
            "users": sorted(users_set),
            "job_types": sorted(types_set),
            "statuses": sorted(statuses_set),
            "sizes": sorted(sizes_set),
        },
    }


def parse_csv_file(filepath: str) -> Dict[str, Any]:
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"CSV file not found: {filepath}")
    with open(filepath, "rb") as f:
        return parse_topaccess_csv(f.read())