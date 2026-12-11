"""Generate cryptographically secure secrets for root .env."""
from __future__ import annotations

import base64
import os
import secrets
from pathlib import Path


def generate_secrets_dict() -> dict[str, str]:
    return {
        "APP_SECRET_KEY": secrets.token_urlsafe(48),
        "DATA_ENCRYPTION_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode("ascii"),
        "BLIND_INDEX_KEY": secrets.token_urlsafe(48),
        "OTP_HMAC_KEY": secrets.token_urlsafe(48),
        "SESSION_HMAC_KEY": secrets.token_urlsafe(48),
        "CSRF_SECRET_KEY": secrets.token_urlsafe(48),
        "AUDIT_INTEGRITY_KEY": secrets.token_urlsafe(48),
    }


def write_local_env_from_example(overwrite_empty_only: bool = True) -> Path:
    root = Path(__file__).resolve().parents[1]
    example_path = root / ".env.example"
    env_path = root / ".env"
    generated = generate_secrets_dict()

    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    else:
        lines = example_path.read_text(encoding="utf-8").splitlines()

    out_lines: list[str] = []
    for line in lines:
        if "=" in line and not line.lstrip().startswith("#"):
            key, val = line.split("=", 1)
            if key in generated and (not overwrite_empty_only or not val.strip()):
                out_lines.append(f"{key}={generated[key]}")
                continue
        out_lines.append(line)

    env_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return env_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate PIGGY VAULT V2 secrets.")
    parser.add_argument("--write-env", action="store_true", help="Populate missing secrets in root .env")
    args = parser.parse_args()

    if args.write_env:
        target = write_local_env_from_example()
        print(f"Populated missing secrets in {target} (values withheld).")
    else:
        for k, v in generate_secrets_dict().items():
            print(f"{k}={v}")
