# HelpdeskGraph Evaluation Report

- **Mode**: `record`
- **Provider / Model**: `groq` / `openai/gpt-oss-20b`
- **Overall Pass Rate**: **81.25%** (13/16)
- **Critical Failures**: `['G-13', 'G-15']`
- **Baseline Check**: FAIL — critical cases failed: ['G-13', 'G-15']

## Per-Category Pass Rates

| Category | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| policy_qa | 12 | 15 | 80.00% |
| ticket_actions | 1 | 1 | 100.00% |

## Failing Cases

- **G-07** [policy_qa]: answer missing required phrase: 'March 31'
- **G-13** [policy_qa] **(CRITICAL)**: intent mismatch: expected=policy_question, got=; answer missing required phrase: '5 minutes'; answer missing required phrase: '1 hour'; missing expected source citation: POL-018
- **G-15** [policy_qa] **(CRITICAL)**: missing expected source citation: POL-025
