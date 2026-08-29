# 🤖 Role Agent Builder — Live Demo Showcase

**Live Demo**: http://167.99.15.16:8081
**Status**: Working, browser-verified

<p align="center">
  <em>An agent that builds other agents — built from any job description.</em>
</p>

## What This Is

This is a **production-ready role agent system** built as a demonstration of AI agent infrastructure. It does two things:

1. **Role Agent Chat** — a working role-specific assistant built from a company's own job description. It speaks the company's terminology, understands their systems, and answers in a dual-layer pattern (immediate answer + "future-state" AI workflow concept).

2. **Role Agent Builder** — paste ANY job description → a complete, working role agent assembles live in ~50 seconds. Identity, response rules, company context, templates, and scenarios are generated end-to-end.

## The Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Employer (browser)                                     │
│  ┌─────────────────┐   ┌──────────────────────────────┐ │
│  │ Role Agent Chat │   │ Role Agent Builder           │ │
│  │ (branded page)  │   │ (paste any JD → new agent)   │ │
│  └────────┬────────┘   └──────────────┬───────────────┘ │
│           │                           │                  │
│           ▼                           ▼                  │
│  ┌─────────────────┐   ┌──────────────────────────────┐ │
│  │ Hermes API      │   │ Builder HTTP service         │ │
│  │ Server (8650)   │   │ (8659)                       │ │
│  └────────┬────────┘   └──────────────┬───────────────┘ │
│           │                           │                  │
│           ▼                           ▼                  │
│  ┌──────────────────────────────────────────────────┐   │
│  │ Hermes Profile (per role)                        │   │
│  │ • SOUL.md = role identity from JD                │   │
│  │ • API server per profile                        │   │
│  │ • Model: hy3-free (no API key required)         │   │
│  └──────────────────────────────────────────────────┘   │
│  VPS: Ubuntu 24.04 · Caddy reverse proxy · systemd      │
└─────────────────────────────────────────────────────────┘
```

## The Build Chain (how a new role agent is made)

1. `hermes profile create <company>-<role>` — isolated profile
2. Write `SOUL.md` from the job description (the JD is the source of truth)
3. Configure model (free tier — no API key needed)
4. Enable API server on a dedicated port
5. Start the profile gateway (systemd, auto-restart)
6. Verify: health check + live chat test

**The entire chain runs in ~50 seconds, fully programmatic, zero human steps.**

## Files

| File | Purpose |
|------|---------|
| `bot-identity.md` | Role identity, why the candidate fits, tone |
| `bot-response-rules.md` | Dual-layer response pattern (REACTIVE + 🔮 Future-state), escalation framework |
| `bot-company-context.md` | Company research, systems, culture, key people |
| `bot-msp-it-bridge.md` | The honest-gap bridge: mapping MSP/IT concepts to real production work |
| `scenarios.md` | 5 demo scenarios demonstrating both response layers |
| `templates/` | Silent-failure playbook, automation proposal, credential/AI-spend review |
| `scripts/role-agent-builder.py` | The CLI builder (6-step chain) |
| `scripts/role-agent-builder-http.py` | HTTP wrapper serving the builder form + API |

## Why This Matters

This isn't a chatbot demo. It's a demonstration of:

- **Agent infrastructure design** — profiles, identity, API servers, lifecycle
- **Prompt/system architecture** — turning a raw JD into structured agent rules
- **The meta-skill** — building the system that builds the agents
- **Live production operation** — deployed on a VPS, served through Caddy, running under systemd

## Live Demo

Try it: **http://167.99.15.16:8081**

- **Option 1**: Chat with the role agent (ask it anything about the role)
- **Option 2**: Build a role agent for another role (paste any JD)

Built by **Frank Cona** — frankjcona@gmail.com · linkedin.com/in/frankjcona
