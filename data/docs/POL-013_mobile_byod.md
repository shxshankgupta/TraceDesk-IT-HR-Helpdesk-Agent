---
id: POL-013
title: Mobile Device Management (BYOD and Corporate Phones) Policy
owner_team: Workplace IT
effective_date: 2026-01-30
version: "2.0"
---

# Mobile Device Management (BYOD and Corporate Phones) Policy

## Scope

This policy applies to all smartphones and tablets accessing NorthstarCorp email, Slack, Okta, or internal calendars—both company-owned devices and personal Bring-Your-Own-Device (BYOD) hardware enrolled through **Workplace IT** mobile device management (MDM).

## Mandatory Security Controls

Any mobile device accessing corporate data must enforce:
- Minimum 6-digit alphanumeric passcode or biometric unlock.
- Automatic screen lock after 2 minutes of inactivity.
- Full-device OS encryption enabled by default.
- Supported OS version within the latest two major releases (no jailbroken or rooted devices).
- Ability for **Information Security** to perform a **selective corporate container wipe** (removing only work email, Slack, and managed apps without erasing personal photos) upon device loss or employee departure.

## BYOD Monthly Stipend

Eligible employees who use a personal smartphone regularly for MFA, Slack, or on-call duties may claim a USD 50 per month mobile stipend (USD 75 per month for designated 24/7 on-call engineers) via payroll. Stipend eligibility requires active enrollment in Jamf/Intune work-profile compliance.

## Corporate-Issued Mobile Devices

Sales field staff, executive assistants, and security incident commanders may qualify for a company-owned iPhone or Pixel managed in fully supervised mode. Corporate phones follow a 24-month upgrade cycle and require Director approval through a `HARDWARE_REQUEST` ticket routed to **Workplace IT**.

## Lost or Stolen Mobile Devices

Employees must report any lost or stolen enrolled mobile device within 2 hours to **Information Security** and **Workplace IT** (see `POL-007`). **Workplace IT** issues an immediate remote lock and corporate wipe command; personal data on BYOD containers remains untouched when selective wipe is used.

## Support SLAs

MDM enrollment failures and work-profile certificate renewals carry a P2 4-hour SLA for on-call personnel and a P3 24-hour SLA for standard staff requests.
