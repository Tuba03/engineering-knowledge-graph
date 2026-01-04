import os
import json
import re
from typing import Dict, Any, Optional
from openai import OpenAI
from dotenv import load_dotenv
from graph.query import GraphQuery

load_dotenv()


class EngineeringBot:
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        self.client = OpenAI(api_key=api_key)
        self.query_engine = GraphQuery()
        self.conversation_history = []

    def _extract_query_intent(self, user_input: str) -> Dict[str, Any]:
        """Extract intent and parameters from user input."""
        fallback_result = self._fallback_parse(user_input)
        if fallback_result.get("intent") != "unknown":
            return fallback_result

        system_prompt = (
            "You are a query parser for an Engineering Knowledge Graph system."
            " Extract the intent and parameters from user questions."
            " Respond ONLY with valid JSON as described."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ]

        try:
            completion = self.client.chat.completions.create(
                model="gpt-3.5-turbo", messages=messages, temperature=0.1
            )

            response = completion.choices[0].message.content or ""
            json_match = re.search(r"\{[^}]+\}", response, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                if parsed.get("params", {}).get("node_name"):
                    node_name = parsed["params"]["node_name"].lower().strip()
                    stop_words = ["the", "a", "an", "if", "goes", "down", "fails", "breaks"]
                    if node_name in stop_words:
                        parsed["params"]["node_name"] = None
                return parsed
            return json.loads(response)
        except Exception:
            return self._fallback_parse(user_input)

    def _fallback_parse(self, user_input: str) -> Dict[str, Any]:
        """Lightweight regex-based intent parser."""
        user_lower = user_input.lower()

        if "who owns" in user_lower:
            match = re.search(r"who owns\s+(?:the\s+)?([a-zA-Z0-9_-]+(?:\s+[a-zA-Z0-9_-]+)?)", user_lower)
            if match:
                node_name = match.group(1).replace(" ", "-")
                return {"intent": "get_owner", "params": {"node_name": node_name}}

        if "what does" in user_lower and "own" in user_lower:
            match = re.search(r"what does\s+(?:the\s+)?([a-zA-Z0-9_-]+(?:\s+team|\s+[-]team)?)\s+own", user_lower)
            if match:
                team_name = match.group(1).replace(" ", "-").replace("--", "-")
                if not team_name.endswith("-team"):
                    team_name = team_name + "-team"
                return {"intent": "get_team_assets", "params": {"team_name": team_name}}

        if "blast radius" in user_lower or "what breaks" in user_lower or "what's affected" in user_lower:
            match = re.search(r"(?:blast radius|breaks|affected).*?(?:if|of|for)\s+([a-zA-Z0-9_-]+)", user_lower)
            if not match:
                match = re.search(r"(?:blast radius|breaks|affected).*?([a-zA-Z0-9_-]+)", user_lower)
            if match:
                return {"intent": "blast_radius", "params": {"node_name": match.group(1)}}

        if "how does" in user_lower and ("connect" in user_lower or "path" in user_lower):
            match = re.search(r"how does\s+([a-zA-Z0-9_-]+)\s+(?:connect|path).*?to\s+([a-zA-Z0-9_-]+)", user_lower)
            if match:
                return {"intent": "path", "params": {"from_name": match.group(1), "to_name": match.group(2)}}

        if "depend" in user_lower:
            match = re.search(r"what does\s+([a-zA-Z0-9_-]+)\s+depend", user_lower)
            if match:
                return {"intent": "downstream", "params": {"node_name": match.group(1)}}
            match = re.search(r"dependenc(?:y|ies)\s+of\s+([a-zA-Z0-9_-]+)", user_lower)
            if match:
                return {"intent": "downstream", "params": {"node_name": match.group(1)}}

        if ("use" in user_lower or "uses" in user_lower) and ("service" in user_lower or "what" in user_lower):
            match = re.search(r"what\s+(?:services?\s+)?(?:use|uses)\s+([a-zA-Z0-9_-]+)", user_lower)
            if match:
                node_name = match.group(1)
                if node_name == "redis":
                    node_name = "redis-main"
                return {"intent": "upstream", "params": {"node_name": node_name}}

        if "who should" in user_lower and ("page" in user_lower or "contact" in user_lower):
            match = re.search(r"(?:who should|should i).*?(?:page|contact).*?(?:if|when)\s+([a-zA-Z0-9_-]+)", user_lower)
            if match:
                return {"intent": "get_owner", "params": {"node_name": match.group(1)}}

        if "if" in user_lower and ("fails" in user_lower or "goes down" in user_lower) and ("what" in user_lower or "affected" in user_lower):
            match = re.search(r"if\s+([a-zA-Z0-9_-]+)\s+(?:fails|goes down)", user_lower)
            if match:
                return {"intent": "blast_radius", "params": {"node_name": match.group(1)}}

        if "database" in user_lower and ("team" in user_lower or "manage" in user_lower):
            match = re.search(r"(?:what\s+databases?\s+does\s+)?(?:the\s+)?([a-zA-Z0-9_-]+(?:\s+team)?)\s+(?:manage|own)", user_lower)
            if match:
                team_name = match.group(1).replace(" ", "-")
                if not team_name.endswith("-team"):
                    team_name = team_name + "-team"
                return {"intent": "get_team_assets", "params": {"team_name": team_name}}

        if "list" in user_lower or "show" in user_lower:
            if "service" in user_lower:
                return {"intent": "get_nodes", "params": {"node_type": "service"}}
            elif "database" in user_lower:
                return {"intent": "get_nodes", "params": {"node_type": "database"}}
            elif "team" in user_lower:
                return {"intent": "get_nodes", "params": {"node_type": "team"}}

        return {"intent": "unknown", "params": {}}

    def _resolve_node_id(self, node_name: str) -> Optional[str]:
        """Resolve node name to node ID."""
        nodes = self.query_engine.get_nodes(filters={"name": node_name})
        if nodes:
            return nodes[0]["id"]

        for prefix in ["service:", "database:", "cache:", "team:"]:
            node_id = f"{prefix}{node_name}"
            node = self.query_engine.get_node(node_id)
            if node:
                return node_id

        return None

    def _suggest_candidates(self, fragment: str, limit: int = 8):
        """Return candidate nodes whose names contain the fragment (case-insensitive)."""
        fragment = (fragment or "").lower()
        try:
            all_nodes = self.query_engine.get_nodes()
        except Exception:
            return []

        matches = [n for n in all_nodes if fragment in (n.get("name") or "").lower()]
        return matches[:limit]

    def _format_response(self, intent: str, result: Any) -> str:
        """Format query results for display."""
        # If the query returned a dict with suggestion candidates, format them first
        if isinstance(result, dict) and "_suggestions" in result:
            suggestions = result.get("_suggestions") or []
            if not suggestions:
                return "I couldn't find any matching items in the knowledge graph."
            resp = "I couldn't find an exact match. Here are similar nodes I found:\n"
            for s in suggestions[:8]:
                name = s.get("name") or "<unknown>"
                ntype = s.get("type") or s.get("node_type") or "unknown"
                nid = s.get("id") or "-"
                resp += f"- {name} ({ntype}) — id: {nid}\n"
            first_name = suggestions[0].get("name") if suggestions else None
            if first_name:
                resp += f"\nYou can ask: 'Who owns {first_name}?' to see owner details."
            return resp

        if result is None:
            return (
                "I couldn't find a matching item in the knowledge graph. "
                "Possible reasons: a typo, the data hasn't been ingested yet, or the name is ambiguous.\n"
                "Try one of these queries:\n"
                "- 'List all services'\n"
                "- 'Who owns payment-service?'\n"
                "- 'What breaks if redis-main goes down?'"
            )

        if intent == "get_owner":
            if isinstance(result, dict):
                team = result.get("team", "Unknown")
                lead = result.get("lead", "Unknown")
                slack = result.get("slack", "Unknown")
                pagerduty = result.get("pagerduty", "Unknown")
                return f"Owned by **{team}**\n- Lead: {lead}\n- Slack: {slack}\n- PagerDuty: {pagerduty}"
            return str(result)

        if intent == "get_team_assets":
            if isinstance(result, list):
                if not result:
                    return "This team doesn't own any assets."
                # Summarize counts by type
                type_counts = {}
                for item in result:
                    t = item.get("type") or item.get("node_type") or "unknown"
                    type_counts[t] = type_counts.get(t, 0) + 1

                summary_parts = [f"{cnt} {t}{'s' if cnt > 1 else ''}" for t, cnt in type_counts.items()]
                summary = ", ".join(summary_parts)

                assets = [f"- {item.get('name','<unknown>')} ({item.get('type') or item.get('node_type') or 'unknown'})" for item in result]
                return f"This team owns {len(result)} assets: {summary}.\n\nAssets:\n" + "\n".join(assets)
            return str(result)

        if intent == "get_nodes":
            if isinstance(result, list):
                if not result:
                    return "No nodes found."
                # Summarize counts by type
                type_counts = {}
                for item in result:
                    t = item.get('type') or item.get('node_type') or 'unknown'
                    type_counts[t] = type_counts.get(t, 0) + 1

                summary_parts = [f"{cnt} {t}{'s' if cnt > 1 else ''}" for t, cnt in type_counts.items()]
                summary = ", ".join(summary_parts)

                items = [f"- {item.get('name','<unknown>')} ({item.get('type', item.get('node_type','unknown'))})" for item in result[:20]]
                return f"Found {len(result)} nodes: {summary}.\n\n" + "\n".join(items)
            return str(result)

        if intent == "downstream":
            if isinstance(result, list):
                if not result:
                    return "No dependencies found."
                # Summarize by type
                type_counts = {}
                for item in result:
                    t = item.get('type') or item.get('node_type') or 'unknown'
                    type_counts[t] = type_counts.get(t, 0) + 1
                summary = ", ".join([f"{c} {t}{'s' if c > 1 else ''}" for t, c in type_counts.items()])
                deps = [f"- {item.get('name','<unknown>')} ({item.get('type', 'unknown')})" for item in result]
                return f"{len(result)} dependencies found: {summary}.\n\n" + "\n".join(deps)
            return str(result)

        if intent == "upstream":
            if isinstance(result, list):
                if not result:
                    return "Nothing depends on this."
                # Summarize by type
                type_counts = {}
                for item in result:
                    t = item.get('type') or item.get('node_type') or 'unknown'
                    type_counts[t] = type_counts.get(t, 0) + 1
                summary = ", ".join([f"{c} {t}{'s' if c > 1 else ''}" for t, c in type_counts.items()])
                deps = [f"- {item.get('name','<unknown>')} ({item.get('type', 'unknown')})" for item in result]
                return f"{len(result)} dependents found: {summary}.\n\n" + "\n".join(deps)
            return str(result)

        if intent == "blast_radius":
            if isinstance(result, dict):
                node = result.get("node", {})
                upstream = result.get("upstream", [])
                teams = result.get("affected_teams", [])

                response = f"**Blast Radius Analysis for {node.get('name', 'Unknown')}:**\n\n"
                response += f"**Affected Services/Resources ({len(upstream)}):**\n"
                for item in upstream[:10]:
                    response += f"- {item['name']} ({item.get('type', 'unknown')})\n"
                if len(upstream) > 10:
                    response += f"... and {len(upstream) - 10} more\n"

                if teams:
                    response += f"\n**Affected Teams:** {', '.join(teams)}"

                return response
            return str(result)

        if intent == "path":
            if isinstance(result, list):
                if not result:
                    return "No path found between these nodes."
                path_str = " → ".join([f"{item['name']} ({item.get('type', 'unknown')})" for item in result])
                return f"**Path:** {path_str}"
            return str(result)

        return str(result)

    def ask(self, user_input: str) -> str:
        parsed = self._extract_query_intent(user_input)
        intent = parsed.get("intent", "unknown")
        params = parsed.get("params", {})

        if intent == "unknown":
            return (
                "I'm not sure how to help with that. Try asking:\n"
                "- 'Who owns payment-service?'\n"
                "- 'What breaks if redis-main goes down?'\n"
                "- 'List all services'\n"
                "- 'How does api-gateway connect to payments-db?'"
            )

        result = None

        if intent == "get_owner":
            node_name = params.get("node_name")
            node_id = params.get("node_id")
            identifier = node_id or (self._resolve_node_id(node_name) if node_name else None)
            if identifier:
                result = self.query_engine.get_owner(identifier)
            else:
                # Fuzzy search for similar names and suggest
                if node_name:
                    candidates = self._suggest_candidates(node_name)
                    if candidates:
                        # If one exact-ish candidate, try its owner
                        if len(candidates) == 1:
                            cand_id = candidates[0]["id"]
                            result = self.query_engine.get_owner(cand_id) or {"_suggestions": [candidates[0]]}
                        else:
                            result = {"_suggestions": candidates}

        elif intent == "get_team_assets":
            team_name = params.get("team_name")
            if team_name:
                if not team_name.endswith("-team"):
                    team_name = team_name + "-team"
                result = self.query_engine.get_team_assets(team_name)

        elif intent == "get_nodes":
            node_type = params.get("node_type")
            result = self.query_engine.get_nodes(node_type=node_type)

        elif intent == "downstream":
            node_name = params.get("node_name")
            node_id = params.get("node_id")
            identifier = node_id or (self._resolve_node_id(node_name) if node_name else None)
            if identifier:
                result = self.query_engine.downstream(identifier)

        elif intent == "upstream":
            node_name = params.get("node_name")
            node_id = params.get("node_id")
            identifier = node_id or (self._resolve_node_id(node_name) if node_name else None)
            if identifier:
                result = self.query_engine.upstream(identifier)

        elif intent == "blast_radius":
            node_name = params.get("node_name")
            node_id = params.get("node_id")
            identifier = node_id or (self._resolve_node_id(node_name) if node_name else None)
            if identifier:
                result = self.query_engine.blast_radius(identifier)

        elif intent == "path":
            from_name = params.get("from_name") or params.get("from_id")
            to_name = params.get("to_name") or params.get("to_id")
            from_id = params.get("from_id") or (self._resolve_node_id(from_name) if from_name else None)
            to_id = params.get("to_id") or (self._resolve_node_id(to_name) if to_name else None)
            if from_id and to_id:
                result = self.query_engine.path(from_id, to_id)

        return self._format_response(intent, result)

    def close(self):
        self.query_engine.close()
