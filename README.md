# SLTAgent (pre-handoff version)

A customer support agent prototype built during my SLT internship, using AWS Bedrock AgentCore (Strands template) with Gemini as the LLM.

## What it can do
- Answer questions from an FAQ list (embedding search with a similarity cutoff)
- Check outages for a given area
- Create a support ticket, only after the customer says yes

## What it can't do yet
- Hand over to a human agent (added in a later version)
- Run on AWS Bedrock models (Gemini is used as a stand-in)

## Run locally
agentcore dev --mode browser

Add your own Gemini key to `agentcore/.env.local` (not included in this repo).
