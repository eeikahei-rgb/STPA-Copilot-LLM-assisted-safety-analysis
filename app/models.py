from sqlalchemy import Column, String, Text
from app.database import Base


class ReportDB(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, index=True)
    project_id = Column(String)
    project_name = Column(String)
    report_json = Column(Text)  # store full report as JSON string
