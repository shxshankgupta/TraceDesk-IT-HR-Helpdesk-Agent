---
id: POL-022
title: Approved AI Tools and Generative AI Usage Policy
owner_team: Information Security
effective_date: 2026-03-10
version: "1.4"
---

# Approved AI Tools and Generative AI Usage Policy

## Purpose

This policy enables employees to adopt generative AI productivity tools safely while protecting NorthstarCorp intellectual property, customer privacy, and regulatory commitments. Ownership is shared between **Information Security** and **Legal & Compliance**.

## Approved Enterprise AI Tools

Only enterprise-licensed AI services with contractual **zero-data-retention (ZDR)** and "no model training on customer data" guarantees may process **Internal** or **Confidential** work content. Currently approved tools include:
- GitHub Copilot Enterprise (code completion and review)
- Approved internal NorthstarCorp RAG Assistant (`HelpdeskGraph`)
- Enterprise-tier ChatGPT/Claude/Gemini workspaces provisioned via Okta SSO by **Workplace IT**

Consumer free-tier chatbots (personal accounts) are **NOT approved** for any company code, internal policies, meeting transcripts, or customer information.

## Restricted Data Prohibition

Employees must NEVER submit **Restricted** data (customer PII, payment card data, PHI, production API keys, passwords, database dumps, or M&A materials) into any external LLM prompt—even enterprise-tier tools—unless explicitly cleared by **Information Security** via a formal Data Protection Impact Assessment (DPIA).

## Human Review and Attribution

All AI-generated code must undergo standard human peer review and automated security/license scanning prior to merging to production. All external-facing customer communications, legal contracts, and published blog posts drafted with AI assistance must be fact-checked for accuracy and hallucinations by a human owner.

## Requesting New AI Tool Evaluations

Teams wishing to pilot a new AI SaaS product, IDE plugin, or LLM model provider must submit a `SOFTWARE_LICENSE` ticket triggering an **Information Security** and **Legal & Compliance** review (standard turnaround: 10 business days, matching `POL-008`). Evaluation requests must describe the intended use case, data classification tier, vendor retention policy, and whether outputs are customer-facing.

## Intellectual Property and Prompt Hygiene

Prompts and system instructions shared across teams must avoid embedding hardcoded API tokens, internal customer identifiers, or private contract terms. When fine-tuning or evaluating internal models with real support transcripts, datasets must first be scrubbed of personal identifiers by **Data Platform** and stored in encrypted repositories with role-based access control. Violations involving PII leakage must be reported as a `SECURITY_INCIDENT` within 1 hour (`POL-007`), and repeated intentional violations may trigger disciplinary review with **Human Resources**.
