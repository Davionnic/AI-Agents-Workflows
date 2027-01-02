from pydantic import BaseModel, Field, field_validator


class Outline(BaseModel):
    total_chapters: int = Field(ge=1)
    titles: list[str] = Field(min_length=1)

    @field_validator("titles")
    @classmethod
    def titles_not_blank(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
        if not cleaned:
            raise ValueError("titles must contain at least one non-blank title")
        return cleaned


class Chapter(BaseModel):
    title: str
    content: str

    @field_validator("title", "content")
    @classmethod
    def field_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("chapter field must not be blank")
        return cleaned


class BookState(BaseModel):
    topic: str
    max_chapters: int = Field(default=5, ge=1)
    outline: Outline | None = None
    chapters: list[Chapter] = Field(default_factory=list)

    @field_validator("topic")
    @classmethod
    def topic_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("topic must not be blank")
        return cleaned