"""SQLAlchemy ORM models — core tables + parse governance tables."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, JSON, Boolean, Index
from sqlalchemy.orm import relationship

from .database import Base


# ========================================================================
# Core Business Tables (existing)
# ========================================================================

class RawInput(Base):
    __tablename__ = "raw_input"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(128), nullable=False, default="manual_input")
    source_type = Column(String(32), nullable=False, default="mixed")
    raw_text = Column(Text, nullable=False)
    file_path = Column(String(512), nullable=True)
    file_type = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    facts = relationship("NormalizedFact", back_populates="raw_input", cascade="all, delete-orphan")
    parse_jobs = relationship("ParseJob", back_populates="raw_input", cascade="all, delete-orphan")


class NormalizedFact(Base):
    __tablename__ = "normalized_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    raw_input_id = Column(Integer, ForeignKey("raw_input.id"), nullable=True)
    parse_result_id = Column(Integer, ForeignKey("parse_results.id"), nullable=True)
    fact_type = Column(String(32), nullable=False)
    flight_no = Column(String(16), nullable=True)
    flight_date = Column(String(16), nullable=True)
    origin = Column(String(3), nullable=True)
    dest = Column(String(3), nullable=True)
    route = Column(String(16), nullable=True)
    awb_no = Column(String(32), nullable=True)
    uld_id = Column(String(32), nullable=True)
    position = Column(String(16), nullable=True)
    cargo_type = Column(String(128), nullable=True)
    pieces = Column(Integer, nullable=True)
    weight_kg = Column(Float, nullable=True)
    chargeable_weight = Column(Float, nullable=True)
    price_100kg = Column(Float, nullable=True)
    price_4t = Column(Float, nullable=True)
    price_5t = Column(Float, nullable=True)
    metadata_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)

    raw_input = relationship("RawInput", back_populates="facts")
    parse_result = relationship("ParseResult", back_populates="facts")

    __table_args__ = (
        Index("idx_nf_fact_type", "fact_type"),
        Index("idx_nf_route", "route"),
        Index("idx_nf_created_at", "created_at"),
        Index("idx_nf_raw_input_id", "raw_input_id"),
        Index("idx_nf_parse_result_id", "parse_result_id"),
    )


class FormulaConfig(Base):
    __tablename__ = "formula_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(16), unique=True, nullable=False)
    name = Column(String(128), nullable=False)
    formula = Column(Text, nullable=False)
    weight = Column(Float, default=1.0)
    scope = Column(String(32), default="global")
    enabled = Column(Integer, default=1)


class IndexResult(Base):
    __tablename__ = "index_result"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(16), nullable=False)
    name = Column(String(128), nullable=False)
    scope = Column(String(32), nullable=False)
    route = Column(String(16), nullable=True)
    value = Column(Float, nullable=False)
    unit = Column(String(32), nullable=True)
    explanation = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# ========================================================================
# Parse Governance Tables (new)
# ========================================================================

class TemplateRule(Base):
    """模板规则定义 — 每种货运单据的识别规则和字段映射."""
    __tablename__ = "template_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    template_code = Column(String(32), unique=True, nullable=False)  # ffm, uld_loading, rate_policy, booking, manual
    template_name = Column(String(128), nullable=False)
    description = Column(Text, nullable=True)
    # 识别特征：关键词、正则模式、文件扩展名
    match_keywords = Column(Text, nullable=True)  # JSON array of keywords
    match_regex = Column(Text, nullable=True)     # JSON array of regex patterns
    match_file_ext = Column(Text, nullable=True)  # JSON array of extensions
    # 该模板使用的字段列表
    required_fields = Column(Text, nullable=True)  # JSON array
    optional_fields = Column(Text, nullable=True)  # JSON array
    # 该模板对应的schema定义
    schema_definition = Column(Text, nullable=True)  # JSON schema
    enabled = Column(Boolean, default=True)
    priority = Column(Integer, default=100)  # 匹配优先级，数字小的优先
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FieldDictionary(Base):
    """字段字典 — 每个字段的定义、格式、校验规则."""
    __tablename__ = "field_dictionary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    field_name = Column(String(64), unique=True, nullable=False)  # weight_kg, route, etc.
    display_name = Column(String(128), nullable=False)
    description = Column(Text, nullable=True)
    data_type = Column(String(32), nullable=False)  # string, integer, float, date, enum
    unit = Column(String(32), nullable=True)        # kg, CBM, %, etc.
    format_pattern = Column(String(128), nullable=True)  # regex pattern for validation
    min_value = Column(Float, nullable=True)
    max_value = Column(Float, nullable=True)
    allowed_values = Column(Text, nullable=True)    # JSON array for enum type
    is_required = Column(Boolean, default=False)
    # 置信度评分规则
    confidence_rules = Column(Text, nullable=True)  # JSON: {"regex_match": 0.9, "range_check": 0.8}
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ParseJob(Base):
    """解析任务 — 追踪每次上传/输入的解析全过程."""
    __tablename__ = "parse_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    raw_input_id = Column(Integer, ForeignKey("raw_input.id"), nullable=True)
    # 识别阶段
    detected_template = Column(String(32), nullable=True)  # 识别出的模板
    template_confidence = Column(Float, nullable=True)      # 模板识别置信度
    # 解析阶段
    status = Column(String(32), default="pending")  # pending, parsing, validating, reviewing, approved, rejected
    llm_model_used = Column(String(64), nullable=True)
    llm_tokens_used = Column(Integer, nullable=True)
    llm_latency_ms = Column(Integer, nullable=True)
    # 校验阶段
    validation_errors = Column(Text, nullable=True)  # JSON array of error objects
    validation_passed = Column(Boolean, default=False)
    # 复核阶段
    needs_review = Column(Boolean, default=False)
    review_reason = Column(Text, nullable=True)
    reviewed_by = Column(String(64), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    # 元数据
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    raw_input = relationship("RawInput", back_populates="parse_jobs")
    parse_results = relationship("ParseResult", back_populates="parse_job", cascade="all, delete-orphan")
    review_items = relationship("FieldReviewQueue", back_populates="parse_job", cascade="all, delete-orphan")


class ParseResult(Base):
    """解析结果 — 每条抽取记录，含每个字段的置信度."""
    __tablename__ = "parse_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parse_job_id = Column(Integer, ForeignKey("parse_jobs.id"), nullable=False)
    raw_input_id = Column(Integer, ForeignKey("raw_input.id"), nullable=True)
    # 抽取的数据
    fact_type = Column(String(32), nullable=False)
    flight_no = Column(String(16), nullable=True)
    flight_date = Column(String(16), nullable=True)
    origin = Column(String(3), nullable=True)
    dest = Column(String(3), nullable=True)
    route = Column(String(16), nullable=True)
    awb_no = Column(String(32), nullable=True)
    uld_id = Column(String(32), nullable=True)
    position = Column(String(16), nullable=True)
    cargo_type = Column(String(128), nullable=True)
    pieces = Column(Integer, nullable=True)
    weight_kg = Column(Float, nullable=True)
    chargeable_weight = Column(Float, nullable=True)
    price_100kg = Column(Float, nullable=True)
    price_4t = Column(Float, nullable=True)
    price_5t = Column(Float, nullable=True)
    # 每个字段的置信度 (JSON: {"weight_kg": 0.95, "route": 0.88})
    field_confidence = Column(Text, default="{}")
    # 整体置信度
    overall_confidence = Column(Float, nullable=True)
    # 状态
    status = Column(String(32), default="pending")  # pending, approved, rejected, corrected
    # 是否已入库
    is_imported = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    parse_job = relationship("ParseJob", back_populates="parse_results")
    facts = relationship("NormalizedFact", back_populates="parse_result")


class FieldReviewQueue(Base):
    """字段复核队列 — 低置信字段等待人工确认."""
    __tablename__ = "field_review_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parse_job_id = Column(Integer, ForeignKey("parse_jobs.id"), nullable=False)
    parse_result_id = Column(Integer, ForeignKey("parse_results.id"), nullable=True)
    # 待复核的字段
    field_name = Column(String(64), nullable=False)
    field_value = Column(Text, nullable=True)       # 当前值
    original_value = Column(Text, nullable=True)    # 原始抽取值
    confidence = Column(Float, nullable=True)
    # 复核状态
    status = Column(String(32), default="pending")  # pending, confirmed, corrected, rejected
    suggested_value = Column(Text, nullable=True)   # 系统建议值
    corrected_value = Column(Text, nullable=True)   # 人工修正值
    review_notes = Column(Text, nullable=True)
    reviewed_by = Column(String(64), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    parse_job = relationship("ParseJob", back_populates="review_items")


class FeedbackSample(Base):
    """反馈样本 — 人工修正后的数据作为训练/提示样本."""
    __tablename__ = "feedback_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    template_code = Column(String(32), nullable=False)
    # 原始文本片段
    raw_text_snippet = Column(Text, nullable=False)
    # 正确的抽取结果
    correct_fields = Column(Text, nullable=False)  # JSON
    # 原始错误结果（如果有）
    original_fields = Column(Text, nullable=True)  # JSON
    # 错误类型分类
    error_type = Column(String(64), nullable=True)  # misclassification, hallucination, format_error, etc.
    # 使用次数
    usage_count = Column(Integer, default=0)
    last_used_at = Column(DateTime, nullable=True)
    # 质量评分
    quality_score = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow)
