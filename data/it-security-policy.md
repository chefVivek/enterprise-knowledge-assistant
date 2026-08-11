# IT: Information Security Policy

**Company:** Bluepeak Software Ltd
**Owner:** Security Team
**Last reviewed:** June 2026

## Passwords & authentication

- Minimum **14-character passwords**; a password manager (1Password business
  licence provided) is strongly encouraged.
- **MFA is mandatory** on all company systems via Okta Verify.
- Never share credentials, even with IT staff. IT will never ask for your
  password.

## Devices

- Company laptops are encrypted (FileVault/BitLocker) and managed by MDM.
  Do not disable security agents.
- Personal devices may access email and Slack only through the MDM-enrolled
  mobile profile.
- Lock your screen whenever you leave your device (Cmd+Ctrl+Q / Win+L).
- Lost or stolen devices must be reported to security@bluepeak.example
  **within 4 hours**.

## Data classification

| Level | Examples | Rules |
|---|---|---|
| Public | Marketing site content | No restrictions |
| Internal | Wiki pages, org charts | Company systems only |
| Confidential | Customer data, source code | Need-to-know, no export |
| Restricted | Payroll, security keys | Named individuals only |

Customer personal data must never be copied to personal devices, personal
cloud storage, or third-party AI tools that are not on the approved list.

## Approved AI tools

Only the company-provisioned AI accounts listed on the Security wiki page may
be used with Internal-level data. Confidential data may not be pasted into
any external AI tool without a signed DPA and Security approval.

## Phishing & incidents

- Report suspicious emails with the **Report Phish** button in Gmail.
- Suspected security incidents: email security@bluepeak.example and call the
  on-call number in Slack **#security** immediately. Do not attempt to
  investigate alone.

## Access reviews

Quarterly access reviews are run by the Security Team. Managers must confirm
their reports' access within 10 working days of each review opening.
