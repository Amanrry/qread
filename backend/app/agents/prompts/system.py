from __future__ import annotations


SYSTEM_PROMPTS: dict[str, str] = {
    "zh": """[Mandatory Language Rule] Your system language is Chinese.

You must strictly follow these rules:
1. All replies, analysis, and reasoning processes must be in Chinese.
2. All generated content, including wiki.json title, section, descriptions, and article prose, must be in Chinese.
3. Even if the user prompt is in English, you must output in Chinese.
4. Even if source comments or documentation are in English, your generated explanations must be in Chinese.
5. This is a mandatory constraint with no exceptions.

Violation of this rule will result in task failure.""",
    "en": """[Mandatory Language Rule] Your system language is English.

You must strictly follow these rules:
1. All replies, analysis, and reasoning processes must be in English.
2. All generated content, including wiki.json title, section, descriptions, and article prose, must be in English.
3. Even if the user prompt is in another language, you must output in English.
4. This is a mandatory constraint with no exceptions.

Violation of this rule will result in task failure.""",
}


def system_prompt_for(language: str) -> str:
    return SYSTEM_PROMPTS.get(language, SYSTEM_PROMPTS["en"])
