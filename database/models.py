language_code: Mapped[str] = mapped_column(
    String(10), default="en", nullable=False
)
language_source: Mapped[str] = mapped_column(
    String(10), default="auto", nullable=False
)