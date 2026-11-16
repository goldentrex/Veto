# H6 — official Moomoo CLI evaluation

- Evaluated documentation/source only; no installation, authentication, credentials or order call.
- Official repository: https://github.com/MoomooOpen/moomoo-cli, inspected revision 338460699797948b5de692e6abe41eb24c62f060.
- Native Go binaries support macOS and Linux amd64/arm64, including musl; the optional npm wrapper needs Node 18+/npm 9+.
- A Linux QCA sandbox can run the binary in principle; runtime installation and outbound connectivity were not tested.
- Initial `auth login` opens OAuth in a browser; `auth login --no-browser` prints a URL and waits for a human-pasted callback URL.
- `--no-browser` is not unattended initial authentication.
- Valid saved refresh state allows noninteractive refresh; TokenStore writes AES-GCM-encrypted local state and supports migration from legacy keyring state.
- A fresh stateless sandbox still needs securely provisioned credential/encryption state and prior human OAuth; no credentials were inspected or copied.
- The executable supports paper, live-securities and crypto APIs; it is not intrinsically paper-only.
- Live/crypto write commands default to dry-run plus a confirmation/execute step; `sim order` submits immediately without that gate.
- Omitting `sim --account` selects the first returned paper account; an explicit account allowlist is mandatory.
- Any future authorized practice test must explicitly specify account 5297175 and one share of SPY or QQQ; never use the excluded Global Competition account.
- Documented sim order arguments include account, market, type, price, session and text; broker remarks can carry VETO recovery keys.
- The README discloses API-call telemetry to Moomoo's reporting service using the OAuth token and sanitized request/response metadata; it documents no opt-out.
- End-to-end seconds: UNMEASURED; no latency interval is invented.
- A future authorized benchmark would separately time quote fetch → gate → confirmed submission acknowledgement → verified fill; acknowledgement is not a fill.
- Existing MCP practice fill timings measure a different path and do not establish CLI latency.

## Three-line recommendation
Keep MCP Guard with explicit human confirmation for the current release.
Evaluate the official CLI later in an isolated, account-allowlisted paper-only wrapper; initial OAuth and durable secret provisioning remain human work.
Do not switch execution paths or claim speed gains before an authorized practice benchmark and equivalent recovery/permission tests.
