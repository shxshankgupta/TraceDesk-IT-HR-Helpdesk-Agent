---
id: POL-003
title: Password Management and Account Recovery Policy
owner_team: Identity & Access Management
effective_date: 2026-01-10
version: "2.5"
---

# Password Management and Account Recovery Policy

## Scope

This policy sets mandatory standards for passwords, passphrases, MFA enrollment, and account recovery across all NorthstarCorp identity systems managed by **Identity & Access Management (IAM)**.

## Password Complexity and Rotation

All corporate Okta and local device passwords must be at least 14 characters long (16 characters recommended for privileged administrator accounts). Passphrases of four or more unrelated dictionary words are encouraged. Passwords must not match any of the previous 12 passwords used by the account and are checked against a breached-credential deny list at creation time. Routine periodic password expiration is disabled for standard SSO accounts backed by phishing-resistant MFA; however, compromised credentials must be rotated immediately within 1 hour of detection. Service account secrets and API tokens must rotate every 90 calendar days.

## Multi-Factor Authentication (MFA)

MFA is mandatory for 100% of employee, contractor, and service-admin logins. Supported methods include Okta Verify FastPass, WebAuthn/FIDO2 hardware keys (two keys issued per engineer), and platform biometrics. New hires must enroll at least two MFA factors within 24 hours of receiving their welcome credentials.

## Lockout and Self-Service Password Reset

Accounts lock automatically after 5 consecutive failed sign-in attempts and remain locked for 15 minutes unless unlocked earlier by self-service or the Service Desk. Employees can trigger a self-service password reset through `id.northstarcorp.internal` using a registered recovery factor.

## Assisted Reset and Identity Verification

When an employee loses all MFA factors or cannot complete self-service reset, they must open a `PASSWORD_RESET` ticket. Service Desk agents are prohibited from resetting passwords or issuing temporary MFA bypass codes over email or chat without live identity verification. Agents must verify the requester via a live video call displaying a government-issued photo ID or manager vouching directly inside the internal HRIS directory. Temporary MFA bypass codes expire after 30 minutes and are single-use only.

## Enterprise Password Manager

Every employee receives a 1Password Business license managed by **IAM**. Storing corporate credentials in personal browser sync accounts, plaintext notes, spreadsheets, or Slack messages is strictly forbidden. Shared team credentials must reside in role-scoped 1Password vaults reviewed every 6 months. SLA response time for P2 password lockouts is 4 hours; P3 general credential questions carry a 24-hour SLA.
