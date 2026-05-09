#!/usr/bin/env python3
"""Mirror of scripts/test-lightcone-auth.mjs — verifies TZAFON_API_KEY."""

from __future__ import annotations

import asyncio
import sys

from claimpilot.config import Settings


async def main() -> None:
    s = Settings()
    if not s.tzafon_api_key.strip():
        print("TZAFON_API_KEY is empty — set it in .env", file=sys.stderr)
        sys.exit(1)

    import httpx

    url = "https://api.tzafon.ai/v1/chat/completions"
    body = {
        "model": "tzafon.northstar-cua-fast",
        "messages": [
            {
                "role": "user",
                "content": "Reply with exactly the two characters OK and nothing else.",
            }
        ],
        "max_tokens": 16,
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {s.tzafon_api_key}",
                "Content-Type": "application/json",
            },
            json=body,
        )

    raw = r.text
    msg = raw
    if r.headers.get("content-type", "").startswith("application/json"):
        data = r.json()
        msg = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", data.get("error", {}).get("message", raw))
        )

    if r.is_error:
        print("Lightcone API request failed:", r.status_code, msg, file=sys.stderr)
        sys.exit(2)

    print("Lightcone chat API OK:", str(msg).strip())


if __name__ == "__main__":
    asyncio.run(main())
