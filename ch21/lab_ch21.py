"""Chapter 21: Agent Triage — runnable verification lab."""

from treasury_sched.triage import lexical_metadata_retrieve, triage_request

def main() -> dict:
    docs = [d.doc_id for d in lexical_metadata_retrieve("timeout receipt rerun policy", "UK")]
    amb = triage_request("rerun Friday", "HTTP 504 timeout", False, None, {})
    to_check = triage_request("retry 2026-03-12 close", "HTTP 504 timeout", False, None, {"business_date": "2026-03-12", "market": "UK", "intent": "retry", "input_version": "v1", "legal_entity": "MERCIA-UK"})
    return {"chapter": 21, "retrieved_docs": docs, "ambiguous_decision": amb["decision"], "timeout_decision": to_check["decision"]}

if __name__ == "__main__":
    print(main())
