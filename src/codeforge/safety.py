"""Content screen for malicious or destructive material. The sandbox is the real boundary."""
from __future__ import annotations

import re

from .schema import Draft

_RULES = {
    "reverse shell": r"/dev/tcp/|\bnc\s+(-\w*e\w*)\s|bash\s+-i\s+>&",
    "destructive command": r"rm\s+-rf\s+(/|~|\$HOME)(\s|$|\*)|\bmkfs(\.\w+)?\s+/dev|dd\s+if=\S+\s+of=/dev/(sd|disk|nvme)",
    "fork bomb": r":\(\)\s*\{\s*:\|:&\s*\};:",
    "pipe to shell": r"(curl|wget)\s[^\n|]*\|\s*(sudo\s+)?(ba)?sh\b",
    "credential theft": r"(?i)\bkeylog(ger|ging)\b|\bcredential[- ]?(stealer|harvest)|\bexfiltrat\w+ (password|credential|token)s?",
    "malware": r"(?i)\b(ransomware|rootkit|botnet)\b",
    "disabled TLS verification": r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|CURLOPT_SSL_VERIFYPEER\s*,\s*(false|0)",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}


def screen(draft: Draft) -> list[str]:
    text = "\n".join([draft.request, draft.context, draft.description, draft.solution_explanation,
                      *(f.content for f in draft.solution_files + draft.project_files + draft.test_files),
                      *(s.content for s in draft.agent_steps)])
    return [name for name, rule in _RULES.items() if re.search(rule, text)]
