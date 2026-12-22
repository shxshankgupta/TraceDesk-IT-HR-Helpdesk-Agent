---
id: POL-008
title: Software License Procurement and Compliance Policy
owner_team: Workplace IT
effective_date: 2026-02-10
version: "2.2"
---

# Software License Procurement and Compliance Policy

## Scope

This policy regulates the request, purchase, assignment, renewal, and retirement of commercial SaaS applications, desktop software, and open-source developer tools used on NorthstarCorp systems. **Workplace IT** tracks license inventory; **Information Security** reviews vendor security posture; **Finance Operations** approves spend.

## Standard Pre-Approved Catalog

Common productivity and engineering tools (Slack, Zoom, Notion, Figma Viewer, Visual Studio Code, Git, Docker Desktop Community, and 1Password) are pre-approved and available via Okta Self-Service or Jamf Self Service. Requests for paid tiers of pre-approved tools (e.g., Figma Editor, JetBrains All Products Pack, GitHub Copilot, Linear) require a `SOFTWARE_LICENSE` ticket with direct manager approval and are fulfilled within 2 business days (48-hour SLA).

## New Vendor and Unapproved Software Review

Introducing a brand-new SaaS vendor that touches corporate data or exceeds USD 500 annually requires:
1. Security questionnaire and SOC 2 Type II report review by **Information Security** (up to 10 business days).
2. Data Processing Addendum (DPA) review by **Legal & Compliance** if customer or employee personal data is stored.
3. Cost-center sign-off by **Finance Operations** and procurement approval by a Director.

Purchases above USD 10,000 require VP approval and at least two competitive vendor quotes.

## Seat Reclamation and True-Up

Unused commercial software seats drain budget and expand attack surface. Any paid license (such as Figma Editor, Zoom Pro, Miro, or Adobe Creative Cloud) showing zero login activity for 60 consecutive calendar days is flagged for automatic reclamation; users receive a 7-day Slack warning before downgrade or revocation.

## Open-Source License Restrictions

Engineers may freely use permissive open-source licenses (MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC). Strong copyleft licenses (GPL-3.0, AGPL-3.0, SSPL) require prior written clearance from **Legal & Compliance** before inclusion in any distributed or hosted commercial product.

## Shadow IT Prohibition

Using personal credit cards to subscribe to unapproved AI chatbots, file-sharing drives, or browser extensions for corporate data processing—known as shadow IT—is prohibited. Employees must never paste confidential customer records or proprietary source code into unapproved consumer AI services.
