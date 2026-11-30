"""Streamlit chat UI for the ERP multi-agent RAG architecture."""

from __future__ import annotations

import streamlit as st

from research.config import get_settings
from research.pipeline import ERPPipeline

st.set_page_config(page_title="ERP Agentic RAG", page_icon="🧠", layout="wide")
settings = get_settings()


@st.cache_resource(show_spinner="Starting ERP pipeline...")
def get_pipeline() -> ERPPipeline:
    return ERPPipeline(settings)


pipeline = get_pipeline()

st.title("ERP Multi-Agent Agentic RAG")
st.caption(
    "Steps 01→10: channels → security → gateway → guardrails → governance → Logfire → "
    "hybrid RAG → agent mesh → ERP tools → async evaluation"
)

with st.sidebar:
    st.header("Request context")
    tenant = st.selectbox("Tenant", sorted(settings.tenants), index=0)
    role = st.selectbox(
        "Role", ["support_agent", "finance_analyst", "erp_operator", "admin"], index=0
    )
    region = st.selectbox("Region", ["eu-central", "eu-west", "us-east", "ap-southeast"])
    channel = st.selectbox("Channel", ["chat", "ticket", "voice", "webhook", "email", "erp_ui"])
    st.divider()
    st.subheader("Index")
    st.write(f"Chunks indexed: **{pipeline.indexed_chunks()}**")
    if st.button("Rebuild PDF index"):
        with st.spinner("Rebuilding ChromaDB + BM25..."):
            count = pipeline.build_index()
            pipeline._retriever = None
        st.success(f"Indexed {count} chunks")
    st.divider()
    st.write(f"Live LLM: `{settings.live_llm_enabled}`")
    st.write(f"Logfire: `{settings.enable_logfire}`")
    if st.button("Run evaluation loop"):
        report = pipeline.evaluate()
        st.json(report.model_dump(mode="json"))

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask about an ERP order, invoice, stock level, GL account or approval..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Running agent mesh..."):
            result = pipeline.run(
                {
                    "message": prompt,
                    "tenant_id": tenant,
                    "role": role,
                    "region": region,
                    "channel": channel,
                }
            )
        st.markdown(result.answer)

        cols = st.columns(4)
        cols[0].metric("Domain", result.domain)
        cols[1].metric("Specialist", result.specialist or "-")
        cols[2].metric("Governance", result.governance_action)
        cols[3].metric("Guardrails", result.guardrail_action)
        st.caption(
            f"trace `{result.trace_id}` · total {result.timings_ms.get('total_ms', 0):.1f}ms "
            f"· eval decision: `{result.evaluation_decision or 'n/a'}`"
        )

        if result.citations:
            with st.expander("Citations (Step 07)"):
                for idx, citation in enumerate(result.citations, start=1):
                    st.write(f"[{idx}] {citation}")
        with st.expander("Timings (ms)"):
            st.json(result.timings_ms)
        with st.expander("Trace events (Step 06 — Pydantic Logfire)"):
            for event in result.trace:
                st.write(
                    f"`{event.step}` · {event.name} · {event.duration_ms:.3f}ms "
                    f"· {event.attributes}"
                )
    st.session_state.messages.append({"role": "assistant", "content": result.answer})
