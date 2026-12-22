---
id: POL-011
title: Data Classification and Handling Policy
owner_team: Information Security
effective_date: 2026-01-25
version: "2.1"
---

# Data Classification and Handling Policy

## Classification Tiers

Every document, database table, spreadsheet, and message created or processed at NorthstarCorp must be classified into one of four sensitivity tiers overseen by **Information Security** and **Legal & Compliance**:
1. **Public**: Marketing copy, public documentation, press releases, and open-source code explicitly approved for external release.
2. **Internal**: Org charts, internal wikis, meeting notes, and operational metrics not containing customer PII or trade secrets.
3. **Confidential**: Source code, roadmaps, financial forecasts, vendor contracts, employee salaries, and non-public security findings.
4. **Restricted**: Customer PII, payment card data (PCI), health records (PHI), production credentials, encryption keys, and M&A materials.

When in doubt about a dataset's sensitivity, treat it as **Confidential** until reviewed by the Data Owner.

## Storage and Encryption Standards

**Restricted** and **Confidential** data must be encrypted at rest using AES-256 and in transit using TLS 1.3. Storing **Restricted** data in local unencrypted downloads folders, personal USB flash drives, or unauthorized public cloud buckets is strictly forbidden. Backups containing **Restricted** records must be tested for restoration integrity quarterly by **Site Reliability Engineering**.

## Sharing and External Transfer

Sharing **Confidential** documents externally requires a signed Mutual Non-Disclosure Agreement (MNDA) verified by **Legal & Compliance**. Files must be shared via approved Google Drive links with expiring permissions (maximum 30 days) or SFTP—never unencrypted email attachments for datasets larger than 10 rows of customer PII.

## Retention and Secure Disposal

Default retention schedules are enforced automatically:
- Application logs: 90 days hot storage, 365 days cold archive.
- Financial and tax records: 7 years.
- Employee HR files: 7 years post-termination (or longer where statutory law mandates).
- Temporary scratch exports: purge within 14 calendar days.

Data deletion requests (GDPR Right to Erasure / CCPA) must be fulfilled within 30 calendar days by **Data Platform** and **Legal & Compliance**.

## Enforcement

Data Loss Prevention (DLP) rules monitor outbound email, Slack file uploads, and cloud-bucket ACL changes. Policy exceptions require written approval from the Chief Information Security Officer (CISO) and expire after 90 days.
