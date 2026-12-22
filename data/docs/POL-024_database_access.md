---
id: POL-024
title: Database Access, Migrations, and Query Safety Policy
owner_team: Data Platform
effective_date: 2026-02-18
version: "2.1"
---

# Database Access, Migrations, and Query Safety Policy

## Scope

This policy governs developer and analyst access to NorthstarCorp's PostgreSQL OLTP databases, Snowflake/BigQuery analytics warehouse, and Redis clusters administered by **Data Platform** and **Site Reliability Engineering (SRE)**.

## Read-Only vs. Write Access

- **Analytics Warehouse**: Standard read access to pseudonymized dashboards and dbt marts requires manager approval via an `ACCESS_REQUEST` ticket (`POL-004`). Direct PII column access requires **Legal & Compliance** and **Data Platform** approval.
- **Production OLTP Databases**: Direct interactive SSH/psql **write access** is strictly prohibited for all routine engineering work. All schema and data mutations must run through peer-reviewed CI/CD migration pipelines (Alembic/Flyway). Emergency hotfixes require JIT break-glass elevation limited to **2 hours** with full session query logging (`POL-004`).

## Query Safety and Rate Limits

Ad-hoc analytical queries against read-replicas must include explicit `LIMIT` clauses and date-partition filters where applicable. Production read-replica statements automatically time out after **30 seconds**; analytics warehouse queries exceeding USD 50 in estimated scan cost require explicit confirmation and **Data Platform** optimization review.

## Local Development Data Hygiene

Developers may NEVER download raw production database dumps containing unmasked customer PII onto laptops or dev environments. Automated nightly pipelines generate masked, synthetic staging snapshots using deterministic hashing for emails, phone numbers, and street addresses.

## Retention, Backups, and Audit

All production database authentication events, privilege escalations, and schema DDL statements are streamed to the central SIEM and retained for **365 calendar days** for SOC 2 and internal compliance audits. Point-in-time recovery and immutable WORM backup rules for production databases are governed by `POL-018` (RPO <= 5 minutes for Tier-1 systems).

## Schema Design and Deprecation Rules

New production tables must document a designated owner team, expected data classification tier (`POL-011`), and retention window in the repository metadata file before deployment. Destructive schema operations—such as dropping columns, truncating tables, or changing column types—require a two-step expand-and-contract rollout coordinated under `POL-017` and verified against staging snapshots. Access issues, role upgrades, and slow-query tuning requests route to **Data Platform** via `DATABASE_ACCESS` tickets (P2 SLA: 4 hours; P3 SLA: 24 hours).
