from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field
from datetime import datetime, time
from typing import List, Optional, Dict
import enum

app = FastAPI(title="Job-Hunting Support System (Full-spec Prototype)")

# --- 1. 定義・マスタ (要件5) ---
class Role(str, enum.Enum):
    STUDENT = "学生"
    TEACHER = "担任"
    COURSE_LEADER = "コース担当"
    ADMIN = "管理者"

class Status(str, enum.Enum):
    DRAFT = "下書き"
    PENDING_TEACHER = "担任審査中"
    PENDING_COURSE = "コース担当審査中"
    APPROVED = "承認済"
    REJECTED = "差し戻し"
    CANCELED = "取りやめ"

# --- 2. データモデル (要件6) ---

class Application(BaseModel):
    id: int
    student_id: str
    company_name: str
    event_type: str
    start_time: datetime
    end_time: datetime
    attendance_rate: float
    is_school_entry: bool = False # 学校申し込みイベント
    status: Status = Status.DRAFT
    ai_warning: bool = False
    ai_comment: Optional[str] = None

class Report(BaseModel):
    app_id: int
    activity_details: str
    next_schedule: str
    is_continuing: bool
    submitted_at: datetime

class ExamReport(BaseModel):
    id: int
    company_name: str
    content: str  # 試験・面接内容
    feedback: str # 所感
    is_public: bool = False # 匿名化後の公開フラグ

# --- 3. 擬似データベース (要件9) ---
db = {
    "users": {
        "S001": {"name": "学生A", "role": Role.STUDENT, "class": "IT01", "attendance": 85.0},
        "T001": {"name": "担任B", "role": Role.TEACHER},
        "C001": {"name": "コース担当C", "role": Role.COURSE_LEADER}
    },
    "applications": [],
    "reports": [],
    "exam_reports": [],
    "school_list": [] # 学校申し込み名簿
}

# --- 4. AIロジック (要件6.6) ---
def ai_assistant_logic(app: Application):
    warnings = []
    # 妥当性チェック
    duration = (app.end_time - app.start_time).total_seconds() / 3600
    if duration > 5.0:
        warnings.append(f"拘束時間({duration}h)が長すぎます。")
    if app.attendance_rate < 90.0:
        warnings.append(f"出席率({app.attendance_rate}%)が低いため、要面談。")
    
    # モチベーション支援メッセージ
    msg = "一歩ずつ進みましょう！" if not warnings else "準備をしっかり行いましょう。"
    
    return len(warnings) > 0, " / ".join(warnings) + f" | AI: {msg}"

# --- 5. 機能実装 (要件6) ---

# 6.2 就職活動申請機能
@app.post("/app/submit")
def submit_application(data: Application):
    # AI判定
    has_warn, comment = ai_assistant_logic(data)
    data.ai_warning = has_warn
    data.ai_comment = comment
    data.status = Status.PENDING_TEACHER
    
    db["applications"].append(data)
    # 通知シミュレーション (要件6.7)
    print(f"【通知】担任へ送信: {data.student_id}が{data.company_name}を申請")
    return {"message": "申請完了", "ai_eval": comment}

# 6.2 承認フロー (担任 -> コース)
@app.post("/app/approve/{app_id}")
def teacher_approve(app_id: int, role: Role):
    for a in db["applications"]:
        if a.id == app_id:
            if role == Role.TEACHER:
                # コース授業に影響するか判定（簡易的に全申請をコース確認へ）
                a.status = Status.PENDING_COURSE
                return {"status": a.status, "msg": "コース担当の承認待ちへ移行"}
            elif role == Role.COURSE_LEADER:
                a.status = Status.APPROVED
                # 学校申し込み名簿への自動登録 (要件6.2)
                if a.is_school_entry:
                    db["school_list"].append({"student": a.student_id, "company": a.company_name})
                return {"status": a.status, "msg": "最終承認完了"}
    raise HTTPException(status_code=404, detail="Not Found")

# 6.3 就職活動報告機能
@app.post("/report/submit")
def submit_daily_report(report: Report):
    db["reports"].append(report)
    # 報告後、未提出の受験報告書があるかチェックを促す
    return {"message": "報告を受理。試験の場合は受験報告書も提出してください。"}

# 6.4 受験報告書機能 (検索・匿名公開)
@app.get("/exam-reports/search")
def search_exam_reports(keyword: str):
    # 匿名化されたデータを検索 (要件6.4)
    results = [r for r in db["exam_reports"] if keyword in r.company_name and r.is_public]
    return results

# 6.5 集計・ダッシュボード
@app.get("/admin/summary")
def get_summary():
    total = len(db["applications"])
    approved = len([a for a in db["applications"] if a.status == Status.APPROVED])
    return {
        "総申請数": total,
        "承認済み": approved,
        "学校申し込み者数": len(db["school_list"])
    }

# 6.6 AI対策支援（チャット型UIシミュレーション）
@app.get("/ai/advice")
def get_ai_advice(company: str):
    # 蓄積データから傾向を提示する体裁
    return {
        "advice": f"{company}の過去の傾向：個人面談が中心です。ガクチカを深掘りしましょう。",
        "similar_cases": 3
    }

# 9. 運用（論理削除）
@app.delete("/app/cancel/{app_id}")
def cancel_application(app_id: int):
    for a in db["applications"]:
        if a.id == app_id:
            a.status = Status.CANCELED # 論理削除 (要件5.1)
            return {"message": "取りやめ処理完了（データはAI学習用に保持）"}
