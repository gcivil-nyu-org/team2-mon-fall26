"""Configure the optional local Agent without printing any credentials."""

import argparse
import getpass
import os
import re
import secrets
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--set-key", action="store_true", help="Privately prompt for a DeepSeek API key"
    )
    args = parser.parse_args()
    target = Path(__file__).resolve().parent.parent / ".env"
    if not target.exists():
        parser.error("Run python3 scripts/create_env.py first.")
    content = target.read_text()

    def put(name, value, replace=False):
        nonlocal content
        pattern = rf"^{re.escape(name)}=.*$"
        match = re.search(pattern, content, flags=re.MULTILINE)
        if match:
            if replace or not match.group().split("=", 1)[1].strip():
                content = re.sub(
                    pattern, lambda _: f"{name}={value}", content, flags=re.MULTILINE
                )
        else:
            content = content.rstrip("\n") + f"\n{name}={value}\n"

    put("AGENT_SERVICE_TOKEN", secrets.token_hex(32))
    put("DEEPSEEK_MODEL", "deepseek-flash")
    put("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    if args.set_key:
        key = getpass.getpass("DeepSeek API key (hidden): ").strip()
        if not key or any(character.isspace() for character in key):
            parser.error("Enter a non-empty API key without whitespace.")
        if any(character in key for character in "\"'#$\\"):
            parser.error("The key contains characters unsupported by this .env helper.")
        put("DEEPSEEK_API_KEY", key, replace=True)
    else:
        put("DEEPSEEK_API_KEY", "")
    fd, temporary = tempfile.mkstemp(prefix=".env-agent-", dir=target.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print("Agent configuration saved to .env. Credentials were not printed.")
    if not args.set_key:
        print(
            "Use --set-key to configure DeepSeek; without a key, search mode is used."
        )


if __name__ == "__main__":
    main()
