from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.deps import get_mentor_service
from app.core.config import Settings
from app.schemas.mentor import MentorStructuredOutput
from app.services.gemini_service import GeminiResult
from app.services.mentor_service import MentorService


class FakeGeminiService:
    def generate_mentor_response(self, system_prompt: str, conversation_contents: list[dict]):
        assert system_prompt
        assert len(conversation_contents) >= 1
        return GeminiResult(
            structured=MentorStructuredOutput(
                reply="What does the shape of `x` become after `view(-1, 128)`?",
                teaching_level="LEVEL 2 — Understanding",
                hint_level=1,
                next_focus="Check tensor dimensions before linear layer",
            ),
            prompt_tokens=100,
            completion_tokens=30,
            total_tokens=130,
            model_name="gemini-test-model",
        )


def test_mentor_chat_persists_messages_and_tokens(client: TestClient, test_settings: Settings) -> None:
    app = client.app
    app.dependency_overrides[get_mentor_service] = lambda: MentorService(
        settings=test_settings,
        gemini_service=FakeGeminiService(),  # type: ignore[arg-type]
    )

    chat_res = client.post("/api/mentor/chat", json={"message": "My PyTorch linear layer fails with a shape mismatch."})
    assert chat_res.status_code == 200
    payload = chat_res.json()
    assert payload["user_message"]["role"] == "user"
    assert payload["mentor_message"]["role"] == "mentor"
    assert payload["mentor_message"]["teaching_level"] == "LEVEL 2 — Understanding"
    assert payload["token_usage"]["total_tokens"] == 130

    history_res = client.get("/api/mentor/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "mentor"

    stats_res = client.get("/api/mentor/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_messages"] == 2
    assert stats["total_api_calls"] == 1
    assert stats["successful_api_calls"] == 1
    assert stats["total_tokens"] == 130


def test_mentor_chat_unconfigured_returns_503_and_logs_failure(client: TestClient) -> None:
    res = client.post("/api/mentor/chat", json={"message": "Hello mentor"})
    assert res.status_code == 503

    stats_res = client.get("/api/mentor/stats")
    stats = stats_res.json()
    assert stats["total_api_calls"] == 1
    assert stats["successful_api_calls"] == 0
