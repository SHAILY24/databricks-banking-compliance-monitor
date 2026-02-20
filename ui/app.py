"""
Banking Transaction Compliance Monitor — Streamlit Dashboard
Connects to Django REST API backend.
"""
import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

API_BASE = "http://localhost:8000/api"

st.set_page_config(
    page_title="Banking Compliance Monitor",
    page_icon="🏦",
    layout="wide",
)


def fetch(endpoint):
    """Fetch data from Django API."""
    try:
        resp = requests.get(f"{API_BASE}/{endpoint}", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return data.get("results", data) if isinstance(data, dict) else data
    except requests.ConnectionError:
        st.error("Cannot connect to backend API. Is Django running on port 8000?")
        return None


def post_action(review_id, action, notes=""):
    """Post workflow action to Django API."""
    try:
        resp = requests.post(
            f"{API_BASE}/reviews/{review_id}/workflow_action/",
            json={"action": action, "notes": notes, "performed_by": "streamlit_user"},
            timeout=10,
        )
        return resp.json()
    except requests.ConnectionError:
        st.error("Cannot connect to backend API.")
        return None


# ── Sidebar ──────────────────────────────────────────────────────────────────
st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Go to",
    ["Dashboard", "Transactions", "Compliance Reviews", "Risk Rules", "Medallion Pipeline"],
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Medallion Architecture**")
st.sidebar.markdown(
    """
    - **Bronze**: Raw ingested transactions
    - **Silver**: Cleansed & validated
    - **Gold**: Risk-scored & enriched
    """
)

# ── Dashboard ────────────────────────────────────────────────────────────────
if page == "Dashboard":
    st.title("Transaction Compliance Dashboard")
    stats = fetch("dashboard/")
    if stats:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Transactions", stats["total_transactions"])
        col2.metric("Flagged", stats["flagged_transactions"])
        col3.metric("Pending Reviews", stats["pending_reviews"])
        col4.metric("Total Volume", f"${stats['total_amount']:,.2f}")

        st.markdown("---")
        c1, c2 = st.columns(2)

        with c1:
            st.subheader("Risk Distribution")
            risk = stats.get("risk_distribution", {})
            if risk:
                fig = px.pie(
                    names=list(risk.keys()),
                    values=list(risk.values()),
                    color=list(risk.keys()),
                    color_discrete_map={
                        "LOW": "#2ecc71", "MEDIUM": "#f39c12",
                        "HIGH": "#e74c3c", "CRITICAL": "#8e44ad",
                    },
                )
                st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.subheader("Medallion Layer Distribution")
            med = stats.get("medallion_distribution", {})
            if med:
                fig = px.bar(
                    x=list(med.keys()),
                    y=list(med.values()),
                    color=list(med.keys()),
                    color_discrete_map={
                        "BRONZE": "#cd7f32", "SILVER": "#c0c0c0", "GOLD": "#ffd700",
                    },
                    labels={"x": "Layer", "y": "Count"},
                )
                st.plotly_chart(fig, use_container_width=True)

# ── Transactions ─────────────────────────────────────────────────────────────
elif page == "Transactions":
    st.title("Transaction Monitor")

    col1, col2, col3 = st.columns(3)
    risk_filter = col1.selectbox("Risk Level", ["All", "LOW", "MEDIUM", "HIGH", "CRITICAL"])
    type_filter = col2.selectbox("Type", ["All", "WIRE", "ACH", "INTERNAL", "FOREX", "CARD"])
    flagged_only = col3.checkbox("Flagged Only")

    endpoint = "transactions/"
    params = []
    if risk_filter != "All":
        params.append(f"risk_level={risk_filter}")
    if type_filter != "All":
        params.append(f"transaction_type={type_filter}")
    if flagged_only:
        params.append("is_flagged=true")
    if params:
        endpoint += "?" + "&".join(params)

    data = fetch(endpoint)
    if data:
        df = pd.DataFrame(data)
        if not df.empty:
            display_cols = [
                "transaction_ref", "transaction_type", "amount", "currency",
                "sender_name", "receiver_name", "risk_level", "risk_score",
                "is_flagged", "medallion_layer", "timestamp",
            ]
            existing = [c for c in display_cols if c in df.columns]
            st.dataframe(df[existing], use_container_width=True, height=500)

            st.subheader("Transaction Amount Distribution")
            fig = px.histogram(
                df, x="amount", color="risk_level", nbins=30,
                color_discrete_map={
                    "LOW": "#2ecc71", "MEDIUM": "#f39c12",
                    "HIGH": "#e74c3c", "CRITICAL": "#8e44ad",
                },
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No transactions match filters.")

# ── Compliance Reviews ───────────────────────────────────────────────────────
elif page == "Compliance Reviews":
    st.title("BPMN Compliance Workflow")

    st.markdown(
        """
        **Workflow**: `PENDING` → `IN_REVIEW` → `ESCALATED` / `APPROVED` / `REJECTED (SAR Filed)`
        """
    )

    reviews = fetch("reviews/")
    if reviews:
        for review in reviews[:20]:
            with st.expander(
                f"Review {str(review['id'])[:8]}... | "
                f"Txn: {review.get('transaction_ref', 'N/A')} | "
                f"Status: {review['status']}"
            ):
                st.json({
                    "Status": review["status"],
                    "Workflow Step": review["workflow_step"],
                    "Assigned To": review.get("assigned_to", "Unassigned"),
                    "Amount": review.get("transaction_amount"),
                    "Created": review["created_at"],
                })

                st.markdown("**Take Action:**")
                c1, c2, c3, c4 = st.columns(4)
                review_id = review["id"]

                if review["status"] == "PENDING":
                    if c1.button("Investigate", key=f"inv_{review_id}"):
                        result = post_action(review_id, "investigate")
                        if result:
                            st.success("Moved to IN_REVIEW")
                            st.rerun()
                    if c2.button("Escalate", key=f"esc_{review_id}"):
                        result = post_action(review_id, "escalate")
                        if result:
                            st.warning("Escalated to manager")
                            st.rerun()

                elif review["status"] in ("IN_REVIEW", "ESCALATED"):
                    if c1.button("Approve", key=f"app_{review_id}"):
                        result = post_action(review_id, "approve", "Cleared after review")
                        if result:
                            st.success("Approved")
                            st.rerun()
                    if c2.button("Reject (SAR)", key=f"rej_{review_id}"):
                        result = post_action(review_id, "reject", "SAR filed")
                        if result:
                            st.error("SAR Filed")
                            st.rerun()
                    if review["status"] == "IN_REVIEW":
                        if c3.button("Escalate", key=f"esc2_{review_id}"):
                            result = post_action(review_id, "escalate")
                            if result:
                                st.warning("Escalated")
                                st.rerun()

                elif review["status"] in ("APPROVED", "REJECTED"):
                    st.info(f"Review completed: {review['status']}")

# ── Risk Rules ───────────────────────────────────────────────────────────────
elif page == "Risk Rules":
    st.title("Risk Scoring Rules (Gold Layer Enrichment)")

    rules = fetch("risk-rules/")
    if rules:
        df = pd.DataFrame(rules)
        st.dataframe(df, use_container_width=True)

# ── Medallion Pipeline ───────────────────────────────────────────────────────
elif page == "Medallion Pipeline":
    st.title("Medallion Architecture Pipeline")

    st.markdown("### Data Flow: Bronze → Silver → Gold")

    # Pipeline visualization
    fig = go.Figure()

    # Nodes
    for i, (label, color, desc) in enumerate([
        ("Bronze\n(Raw Ingestion)", "#cd7f32", "Raw transaction feeds from core banking"),
        ("Silver\n(Cleansed)", "#c0c0c0", "Validated, deduplicated, standardized"),
        ("Gold\n(Enriched)", "#ffd700", "Risk-scored, compliance-tagged, aggregated"),
    ]):
        fig.add_trace(go.Scatter(
            x=[i * 2], y=[0], mode="markers+text", text=[label],
            textposition="bottom center",
            marker=dict(size=60, color=color, line=dict(width=2, color="black")),
            showlegend=False,
        ))

    # Arrows
    for x_start in [0, 2]:
        fig.add_annotation(
            x=x_start + 1.5, y=0, ax=x_start + 0.5, ay=0,
            xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=2, arrowwidth=2,
        )

    fig.update_layout(
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-0.5, 4.5]),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-1, 1]),
        height=250, margin=dict(l=0, r=0, t=0, b=80),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("#### Bronze Layer")
        st.markdown(
            """
            - Raw transaction ingestion
            - Source: Core banking, SWIFT, card networks
            - Schema-on-read, append-only
            - Delta Lake format
            """
        )
    with col2:
        st.markdown("#### Silver Layer")
        st.markdown(
            """
            - Data quality checks
            - Deduplication
            - Currency normalization
            - Schema enforcement
            - PII masking
            """
        )
    with col3:
        st.markdown("#### Gold Layer")
        st.markdown(
            """
            - Risk score computation
            - Compliance rule evaluation
            - Aggregated views
            - Ready for dashboards & reporting
            - Unity Catalog certified
            """
        )

    # Show pipeline stats from actual data
    stats = fetch("dashboard/")
    if stats:
        med = stats.get("medallion_distribution", {})
        st.markdown("### Current Pipeline Stats")
        c1, c2, c3 = st.columns(3)
        c1.metric("Bronze Records", med.get("BRONZE", 0))
        c2.metric("Silver Records", med.get("SILVER", 0))
        c3.metric("Gold Records", med.get("GOLD", 0))
