import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ==================================
# KONFIGURASI DASHBOARD
# ==================================

st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption(
    "Pipeline: USGS API → PySpark → Supabase PostgreSQL → Streamlit Cloud"
)

# ==================================
# KONEKSI DATABASE
# ==================================

@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"}
    )

    return create_engine(url, pool_pre_ping=True)


# ==================================
# LOAD DATA
# ==================================

@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()

    with engine.connect() as conn:
        df_clean = pd.read_sql(
            text("""
                SELECT * FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            conn
        )

    return df_clean


if st.button("🔄 Refresh Data from Supabase"):
    load_data.clear()
    st.rerun()

df_clean = load_data()

# ==================================
# PREPARASI DATA
# ==================================

if not df_clean.empty:

    # Kategori magnitudo
    df_clean["magnitude_category"] = pd.cut(
        df_clean["magnitude"],
        bins=[-float("inf"), 3.0, 4.0, 5.0, float("inf")],
        labels=["Minor", "Light", "Moderate", "Strong"],
        right=False
    )

    # Kategori kedalaman
    df_clean["depth_category"] = (
        df_clean["depth_category"]
        .fillna("Unknown")
    )

    # ==================================
    # FILTER SIDEBAR
    # ==================================

    st.sidebar.header("Filter Data")

    min_mag = st.sidebar.slider(
        "Minimum Magnitude",
        0.0, 8.0, 2.0, 0.5
    )

    magnitude_options = [
        "Minor", "Light", "Moderate", "Strong"
    ]

    selected_categories = st.sidebar.multiselect(
        "Filter Kategori Magnitudo",
        options=magnitude_options,
        default=magnitude_options
    )

    search_place = st.sidebar.text_input(
        "Search Location",
        placeholder="Contoh: Alaska, Japan"
    )

    # ==================================
    # FILTER DATA
    # ==================================

    filtered = df_clean[
        (df_clean["magnitude"] >= min_mag) &
        (df_clean["magnitude_category"].isin(selected_categories))
    ].copy()

    if search_place:
        filtered = filtered[
            filtered["place"].str.contains(
                search_place,
                case=False,
                na=False
            )
        ]

    # ==================================
    # KPI DASHBOARD
    # ==================================

    st.subheader("Earthquake Statistics")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Events",
        len(filtered)
    )

    c2.metric(
        "Average Magnitude",
        f"{filtered['magnitude'].mean():.2f}"
        if len(filtered) else "0.00"
    )

    c3.metric(
        "Maximum Magnitude",
        f"{filtered['magnitude'].max():.2f}"
        if len(filtered) else "0.00"
    )

    c4.metric(
        "Tsunami Alerts",
        int(filtered["tsunami"].fillna(0).sum())
        if len(filtered) else 0
    )

    st.divider()

    # ==================================
    # GRAFIK KATEGORI MAGNITUDO
    # ==================================

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Events by Magnitude Category")

        magnitude_summary = (
            filtered.groupby(
                "magnitude_category",
                observed=False
            )
            .size()
            .reset_index(name="total_events")
        )

        fig_magnitude = px.bar(
            magnitude_summary,
            x="magnitude_category",
            y="total_events",
            color="magnitude_category",
            text="total_events",
            title="Earthquake Magnitude Distribution"
        )

        st.plotly_chart(
            fig_magnitude,
            use_container_width=True
        )

    # ==================================
    # GRAFIK DISTRIBUSI KEDALAMAN
    # ==================================

    with col2:
        st.subheader("Events by Depth Category")

        depth_summary = (
            filtered.groupby("depth_category")
            .size()
            .reset_index(name="total_events")
        )

        fig_depth = px.bar(
            depth_summary,
            x="depth_category",
            y="total_events",
            color="depth_category",
            text="total_events",
            title="Earthquake Depth Distribution",
            category_orders={
                "depth_category": [
                    "Shallow",
                    "Intermediate",
                    "Deep",
                    "Unknown"
                ]
            }
        )

        st.plotly_chart(
            fig_depth,
            use_container_width=True
        )

    st.divider()

    # ==================================
    # PETA LOKASI GEMPA
    # ==================================

    st.subheader("🌍 Earthquake Epicenter Map")

    if len(filtered) > 0:
        st.map(
            filtered.rename(
                columns={
                    "latitude": "lat",
                    "longitude": "lon"
                }
            )
        )
    else:
        st.info("Tidak ada data yang sesuai filter.")

    st.divider()

    # ==================================
    # TABEL DATA
    # ==================================

    st.subheader("Cleaned Earthquake Records")

    st.dataframe(
        filtered,
        use_container_width=True
    )

    st.caption(
        f"Menampilkan {len(filtered)} data gempa."
    )

else:
    st.warning(
        "Belum ada data gempa di database Supabase."
    )
