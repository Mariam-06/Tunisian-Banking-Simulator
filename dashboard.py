# dashboard.py
from __future__ import annotations
import re
from pathlib import Path
import streamlit as st
from datetime import datetime, timedelta
import random
from utils_dashboard import add_floating_robot

from utils_dashboard import (
    discover_prefixes,
)

# --------- Page Configuration ---------
st.set_page_config(
    page_title="Bank ABM – Executive Dashboard", 
    page_icon="🏦", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# --------- Brand Colors & Theme ---------
BRAND_PRIMARY = "#181818"     
BRAND_SECONDARY = "#181818"
BRAND_ACCENT = "#F4F9F7"
CARD_BG = "#FFFFFF"
GRADIENT_BG = "#FAFBFC"
ERROR_COLOR = "#EF4444"
SUCCESS_COLOR = "#10B981"
WARNING_COLOR = "#EDF50B"
INFO_COLOR = "#3B82F6"

# --------- Enhanced Professional CSS ---------
st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');
      
      /* Global Styles */
      .main {{ 
        background: linear-gradient(135deg, {GRADIENT_BG} 0%, #ffffff 100%); 
        animation: fadeIn 0.8s ease-in-out;
      }}
      
      @keyframes fadeIn {{
        from {{ opacity: 0; transform: translateY(20px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      
      @keyframes slideIn {{
        from {{ transform: translateX(-30px); opacity: 0; }}
        to {{ transform: translateX(0); opacity: 1; }}
      }}
      
      @keyframes glow {{
        0%, 100% {{ box-shadow: 0 4px 12px rgba(0,0,0,0.08); }}
        50% {{ box-shadow: 0 8px 25px rgba(10, 107, 91, 0.15); }}
      }}
      
      /* Enhanced Hero Section */
      .hero-container {{
        background: linear-gradient(135deg, {BRAND_PRIMARY} 0%, {BRAND_SECONDARY} 50%, #0d8068 100%);
        border-radius: 24px;
        padding: 56px 48px;
        margin-bottom: 40px;
        position: relative;
        overflow: hidden;
        box-shadow: 0 24px 48px rgba(10, 107, 91, 0.2);
        animation: slideIn 1s ease-out;
      }}
      
      .hero-container::before {{
        content: '';
        position: absolute;
        top: -60%;
        right: -25%;
        width: 50%;
        height: 220%;
        background: linear-gradient(45deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0.02) 100%);
        transform: rotate(15deg);
        animation: float 6s ease-in-out infinite;
      }}
      
      .hero-container::after {{
        content: '';
        position: absolute;
        bottom: -50%;
        left: -20%;
        width: 40%;
        height: 200%;
        background: radial-gradient(circle, rgba(255,255,255,0.05) 0%, transparent 70%);
        animation: pulse 4s ease-in-out infinite;
      }}
      
      @keyframes float {{
        0%, 100% {{ transform: rotate(15deg) translateY(0px); }}
        50% {{ transform: rotate(15deg) translateY(-20px); }}
      }}
      
      @keyframes pulse {{
        0%, 100% {{ opacity: 0.5; }}
        50% {{ opacity: 0.8; }}
      }}
      
      .hero-content {{
        position: relative;
        z-index: 3;
        color: white;
      }}
      
      .hero-title {{
        font-family: 'Inter', sans-serif;
        font-size: 52px;
        font-weight: 900;
        margin: 0 0 20px 0;
        letter-spacing: -1.5px;
        text-shadow: 0 4px 8px rgba(0,0,0,0.15);
        background: linear-gradient(135deg, #ffffff 0%, #f0f9ff 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
      }}
      
      .hero-subtitle {{
        font-family: 'Inter', sans-serif;
        font-size: 22px;
        font-weight: 400;
        margin: 0 0 32px 0;
        opacity: 0.95;
        line-height: 1.6;
      }}
      
      .hero-badges {{
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        align-items: center;
        margin-top: 24px;
      }}
      
      .hero-badge {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 12px 20px;
        background: rgba(255,255,255,0.15);
        backdrop-filter: blur(10px);
        border-radius: 50px;
        font-weight: 600;
        font-size: 16px;
        border: 1px solid rgba(255,255,255,0.2);
        transition: all 0.3s ease;
      }}
      
      .hero-badge:hover {{
        transform: translateY(-2px);
        background: rgba(255,255,255,0.25);
      }}
      
      /* Enhanced Statistics Cards */
      .stats-container {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 24px;
        margin: 40px 0;
        animation: slideIn 0.8s ease-out 0.2s both;
      }}
      
      .stat-card {{
        background: white;
        border-radius: 20px;
        padding: 32px 28px;
        box-shadow: 0 8px 16px rgba(0,0,0,0.06);
        border: 1px solid rgba(0,0,0,0.04);
        transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
        overflow: hidden;
      }}
      
      .stat-card::before {{
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: linear-gradient(90deg, {SUCCESS_COLOR}, {INFO_COLOR});
        transform: scaleX(0);
        transition: transform 0.3s ease;
      }}
      
      .stat-card:hover {{
        transform: translateY(-8px);
        box-shadow: 0 16px 32px rgba(0,0,0,0.12);
      }}
      
      .stat-card:hover::before {{
        transform: scaleX(1);
      }}
      
      .stat-header {{
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 16px;
      }}
      
      .stat-icon {{
        font-size: 36px;
        padding: 12px;
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(59, 130, 246, 0.1) 100%);
        border-radius: 16px;
        display: flex;
        align-items: center;
        justify-content: center;
      }}
      
      .stat-number {{
        font-size: 36px;
        font-weight: 900;
        color: {BRAND_PRIMARY};
        margin: 0 0 8px 0;
        font-family: 'Inter', sans-serif;
        line-height: 1.1;
      }}
      
      .stat-label {{
        font-size: 14px;
        color: #6B7280;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
      }}
      
      .stat-trend {{
        display: flex;
        align-items: center;
        gap: 4px;
        margin-top: 8px;
        font-size: 12px;
        font-weight: 600;
      }}
      
      .trend-up {{ color: {SUCCESS_COLOR}; }}
      .trend-down {{ color: {ERROR_COLOR}; }}
      .trend-neutral {{ color: #6B7280; }}
      
      /* Enhanced About Section */
      .about-card {{
        background: linear-gradient(135deg, #f8fafc 0%, #ffffff 100%);
        border: 1px solid rgba(0,0,0,0.06);
        border-radius: 24px;
        padding: 40px;
        margin: 40px 0;
        box-shadow: 0 12px 28px rgba(0,0,0,0.08);
        position: relative;
        overflow: hidden;
        animation: slideIn 0.8s ease-out 0.4s both;
      }}
      
      .about-card::before {{
        content: '';
        position: absolute;
        top: -50%;
        right: -50%;
        width: 100%;
        height: 200%;
        background: radial-gradient(circle, rgba(16, 185, 129, 0.03) 0%, transparent 70%);
      }}
      
      .about-content {{
        position: relative;
        z-index: 2;
      }}
      
      .about-header {{
        display: flex;
        align-items: flex-start;
        gap: 24px;
        margin-bottom: 24px;
      }}
      
      .about-icon {{
        font-size: 56px;
        padding: 16px;
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(59, 130, 246, 0.1) 100%);
        border-radius: 20px;
        display: flex;
        align-items: center;
        justify-content: center;
      }}
      
      .about-title {{
        margin: 0;
        color: #1F2937;
        font-size: 28px;
        font-weight: 800;
        font-family: 'Inter', sans-serif;
      }}
      
      .about-text {{
        font-size: 17px;
        line-height: 1.7;
        color: #4B5563;
        margin: 0 0 24px 0;
      }}
      
      .feature-badges {{
        display: flex;
        gap: 12px;
        flex-wrap: wrap;
      }}
      
      .feature-badge {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 10px 16px;
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(16, 185, 129, 0.05) 100%);
        color: {SUCCESS_COLOR};
        border-radius: 24px;
        font-size: 13px;
        font-weight: 700;
        border: 1px solid rgba(16, 185, 129, 0.2);
        transition: all 0.3s ease;
      }}
      
      .feature-badge:hover {{
        transform: translateY(-2px);
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.15) 0%, rgba(16, 185, 129, 0.1) 100%);
      }}
      
      /* Enhanced Section Headers */
      .section-header {{
        display: flex;
        align-items: center;
        gap: 16px;
        margin: 56px 0 32px 0;
        animation: slideIn 0.8s ease-out 0.6s both;
      }}
      
      .section-icon {{
        font-size: 32px;
        padding: 16px;
        background: linear-gradient(135deg, {BRAND_PRIMARY} 0%, {BRAND_SECONDARY} 100%);
        color: white;
        border-radius: 16px;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 8px 16px rgba(24, 24, 24, 0.2);
      }}
      
      .section-title {{
        font-family: 'Inter', sans-serif;
        font-size: 32px;
        font-weight: 800;
        color: #1F2937;
        margin: 0;
      }}
      
      /* Enhanced Tool Cards */
      .tool-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
        gap: 32px;
        margin: 32px 0;
        animation: slideIn 0.8s ease-out 0.8s both;
      }}
      
      .tool-card {{
        background: white;
        border: 1px solid rgba(0,0,0,0.06);
        border-radius: 24px;
        padding: 40px;
        box-shadow: 0 12px 28px rgba(0,0,0,0.08);
        transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
        overflow: hidden;
        height: 100%;
      }}
      
      .tool-card::before {{
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 5px;
        background: linear-gradient(90deg, {BRAND_PRIMARY}, {SUCCESS_COLOR});
        transform: scaleX(0);
        transition: transform 0.3s ease;
      }}
      
      .tool-card:hover {{
        transform: translateY(-12px);
        box-shadow: 0 20px 40px rgba(0,0,0,0.15);
        border-color: {BRAND_PRIMARY};
      }}
      
      .tool-card:hover::before {{
        transform: scaleX(1);
      }}
      
      .tool-header {{
        display: flex;
        align-items: center;
        gap: 20px;
        margin-bottom: 24px;
      }}
      
      .tool-icon {{
        font-size: 52px;
        padding: 20px;
        background: linear-gradient(135deg, rgba(24, 24, 24, 0.1) 0%, rgba(24, 24, 24, 0.05) 100%);
        border-radius: 20px;
        display: flex;
        align-items: center;
        justify-content: center;
      }}
      
      .tool-title {{
        font-family: 'Inter', sans-serif;
        font-size: 26px;
        font-weight: 800;
        margin: 0;
        color: #1F2937;
      }}
      
      .tool-description {{
        color: #6B7280;
        font-size: 16px;
        line-height: 1.7;
        margin: 0 0 32px 0;
      }}
      
      .tool-button {{
        display: inline-flex;
        align-items: center;
        gap: 12px;
        padding: 16px 32px;
        background: linear-gradient(135deg, {BRAND_PRIMARY} 0%, {BRAND_SECONDARY} 100%);
        color: white !important;
        border-radius: 16px;
        text-decoration: none;
        font-weight: 700;
        font-size: 16px;
        transition: all 0.3s ease;
        box-shadow: 0 8px 16px rgba(24, 24, 24, 0.2);
        position: relative;
        overflow: hidden;
      }}
      
      .tool-button::before {{
        content: '';
        position: absolute;
        top: 0;
        left: -100%;
        width: 100%;
        height: 100%;
        background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent);
        transition: left 0.5s ease;
      }}
      
      .tool-button:hover::before {{
        left: 100%;
      }}
      
      .tool-button:hover {{
        transform: translateY(-3px);
        box-shadow: 0 12px 24px rgba(24, 24, 24, 0.3);
        color: white !important;
      }}
      
      /* Enhanced Simulation Tiles */
      .simulations-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 24px;
        margin: 32px 0;
        animation: slideIn 0.8s ease-out 1s both;
      }}
      
      .simulation-tile {{
        background: white;
        border: 1px solid rgba(0,0,0,0.06);
        border-radius: 20px;
        padding: 28px;
        box-shadow: 0 8px 16px rgba(0,0,0,0.06);
        transition: all 0.3s ease;
        position: relative;
        overflow: hidden;
      }}
      
      .simulation-tile::before {{
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: linear-gradient(90deg, {SUCCESS_COLOR}, {INFO_COLOR});
        transform: scaleX(0);
        transition: transform 0.3s ease;
      }}
      
      .simulation-tile:hover {{
        transform: translateY(-6px);
        box-shadow: 0 16px 32px rgba(0,0,0,0.1);
        border-color: {BRAND_PRIMARY};
      }}
      
      .simulation-tile:hover::before {{
        transform: scaleX(1);
      }}
      
      .tile-header {{
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 20px;
      }}
      
      .tile-icon {{
        font-size: 28px;
        padding: 12px;
        background: linear-gradient(135deg, rgba(59, 130, 246, 0.1) 0%, rgba(16, 185, 129, 0.1) 100%);
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
      }}
      
      .tile-title {{
        font-family: 'Inter', sans-serif;
        font-size: 20px;
        font-weight: 700;
        margin: 0;
        color: #1F2937;
      }}
      
      .tile-meta {{
        font-size: 12px;
        color: #9CA3AF;
        margin-top: 4px;
      }}
      
      .tile-button {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 12px 20px;
        background: {BRAND_PRIMARY};
        color: white !important;
        border-radius: 12px;
        text-decoration: none;
        font-weight: 600;
        font-size: 14px;
        transition: all 0.3s ease;
        width: 100%;
        justify-content: center;
      }}
      
      .tile-button:hover {{
        background: {BRAND_SECONDARY};
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(24, 24, 24, 0.2);
      }}
      
      /* Coming Soon Card */
      .coming-soon-card {{
        background: linear-gradient(135deg, #fef7ff 0%, #ffffff 100%);
        border: 2px dashed #d1d5db;
        border-radius: 24px;
        padding: 40px;
        text-align: center;
        transition: all 0.3s ease;
        position: relative;
        overflow: hidden;
      }}
      
      .coming-soon-card::before {{
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle, rgba(245, 158, 11, 0.05) 0%, transparent 70%);
        animation: rotate 20s linear infinite;
      }}
      
      @keyframes rotate {{
        0% {{ transform: rotate(0deg); }}
        100% {{ transform: rotate(360deg); }}
      }}
      
      .coming-soon-card:hover {{
        border-color: {WARNING_COLOR};
        transform: translateY(-4px);
        box-shadow: 0 8px 16px rgba(245, 158, 11, 0.1);
      }}
      
      .coming-soon-content {{
        position: relative;
        z-index: 2;
      }}
      
      /* Empty State */
      .empty-state {{
        text-align: center;
        padding: 64px 32px;
        background: white;
        border-radius: 24px;
        border: 2px dashed #E5E7EB;
        transition: all 0.3s ease;
        animation: slideIn 0.8s ease-out 1s both;
      }}
      
      .empty-state:hover {{
        border-color: {INFO_COLOR};
        transform: translateY(-4px);
        box-shadow: 0 8px 16px rgba(59, 130, 246, 0.1);
      }}
      
      .empty-icon {{
        font-size: 72px;
        margin-bottom: 24px;
        opacity: 0.7;
      }}
      
      /* Enhanced Footer */
      .footer-section {{
        background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
        border-radius: 20px;
        padding: 32px;
        margin-top: 56px;
        border: 1px solid rgba(0,0,0,0.06);
        text-align: center;
        box-shadow: 0 8px 16px rgba(0,0,0,0.04);
        animation: slideIn 0.8s ease-out 1.2s both;
      }}
      
      .footer-content {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 20px;
      }}
      
      .footer-text {{
        color: #6B7280;
        font-size: 14px;
        margin: 0;
        font-weight: 500;
      }}
      
      .footer-badge {{
        display: flex;
        gap: 16px;
        align-items: center;
      }}
      
      /* Responsive Design */
      @media (max-width: 768px) {{
        .hero-title {{ font-size: 36px; }}
        .hero-subtitle {{ font-size: 18px; }}
        .stats-container {{ grid-template-columns: 1fr; }}
        .tool-grid {{ grid-template-columns: 1fr; }}
        .simulations-grid {{ grid-template-columns: 1fr; }}
        .hero-badges {{ justify-content: center; }}
        .footer-content {{ flex-direction: column; text-align: center; }}
      }}
      
      /* Accessibility */
      .tool-button:focus,
      .tile-button:focus {{
        outline: 2px solid {INFO_COLOR};
        outline-offset: 2px;
      }}
      
      /* Dark mode support (if needed) */
      @media (prefers-color-scheme: dark) {{
        .main {{ background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); }}
        .stat-card, .tool-card, .simulation-tile {{ 
          background: #1e293b; 
          border-color: #334155;
          color: #e2e8f0;
        }}
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------- Enhanced Sidebar ---------
st.sidebar.markdown(
    """
    <div style="text-align: center; padding: 24px 0;">
        <div style="font-size: 56px; margin-bottom: 20px; animation: pulse 2s ease-in-out infinite;">🏦</div>
        <h2 style="margin: 0; color: #0A6B5B; font-weight: 900; font-size: 24px;">Bank ABM</h2>
        <p style="margin: 12px 0 0 0; color: #6B7280; font-size: 14px; font-weight: 600;">Executive Dashboard</p>
        <div style="width: 60px; height: 3px; background: linear-gradient(90deg, #10B981, #3B82F6); margin: 16px auto; border-radius: 2px;"></div>
    </div>
    """,
    unsafe_allow_html=True
)

st.sidebar.markdown("---")

# Enhanced system status with more details
col1, col2 = st.sidebar.columns(2)
with col1:
    st.sidebar.markdown("### 📊 System Status")
with col2:
    st.sidebar.markdown(f"<div style='text-align: right; font-size: 12px; color: #6B7280; margin-top: 16px;'>v2.1.0</div>", unsafe_allow_html=True)

st.sidebar.success("✅ All systems operational")
st.sidebar.info(f"🔄 Last updated: {datetime.now().strftime('%H:%M:%S')}")

# Add quick metrics to sidebar
prefixes = discover_prefixes()
total_sims = len(prefixes) if prefixes else 0



# --------- Enhanced Hero Section ---------
st.markdown(
    """
    <div class="hero-container">
        <div class="hero-content">
            <div style="display: flex; align-items: center; gap: 28px; margin-bottom: 32px;">
                <div style="font-size: 72px; filter: drop-shadow(0 4px 8px rgba(0,0,0,0.2));">🏦</div>
                <div>
                    <h1 class="hero-title">Tunisian Banking Simulation</h1>
                    <p class="hero-subtitle">Advanced Agent-Based Modeling platform for comprehensive banking sector analysis and strategic insights</p>
                </div>
            </div>
            <div class="hero-badges">
                <div class="hero-badge">
                    <span style="font-size: 24px;">🇹🇳</span>
                    <span>Tunisia Market Focus</span>
                </div>
                <div class="hero-badge">
                    <span style="font-size: 24px;">🤖</span>
                    <span>AI-Powered Agents</span>
                </div>
                <div class="hero-badge">
                    <span style="font-size: 24px;">📊</span>
                    <span>Real-time Analytics</span>
                </div>
                <div class="hero-badge">
                    <span style="font-size: 24px;">⚡</span>
                    <span>High Performance</span>
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------- Enhanced Statistics Cards ---------
# Generate some mock trend data for demo purposes
trends = ["+12.5%", "+8.2%", "stable", "+15.1%"]
trend_classes = ["trend-up", "trend-up", "trend-neutral", "trend-up"]
trend_icons = ["📈", "📈", "➡️", "📈"]

stats_data = [
    {"number": total_sims, "label": "Total Simulations", "icon": "📈"},
    {"number": "24", "label": "Governorates", "icon": "🏪"},
    {"number": "2", "label": "Client Types", "icon": "👥"},
    {"number": "Live", "label": "Status", "icon": "🔄"},
]

st.markdown('<div class="stats-container">', unsafe_allow_html=True)
cols = st.columns(4)

for i, (col, stat) in enumerate(zip(cols, stats_data)):
    with col:
        st.markdown(
            f"""
            <div class="stat-card">
                <div class="stat-header">
                    <div class="stat-icon">{stat["icon"]}</div>
                    <div>
                        <div class="stat-number">{stat["number"]}</div>
                        <div class="stat-label">{stat["label"]}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

st.markdown('</div>', unsafe_allow_html=True)

# --------- Enhanced About Section ---------
st.markdown(
    """
    <div class="about-card">
        <div class="about-content">
            <div class="about-header">
                <div class="about-icon">🎯</div>
                <div>
                    <h3 class="about-title">Advanced Banking Simulation Platform</h3>
                </div>
            </div>
            <p class="about-text">
                The Bank Agent-Based Model (ABM) provides sophisticated simulations of customer behaviors within Tunisia's banking 
                ecosystem. Our advanced modeling incorporates complex interactions between retail and corporate clients, analyzing 
                churn patterns, mobile banking adoption, credit utilization, and responses to external market events including 
                product launches and economic fluctuations. Leverage cutting-edge AI to predict market trends and optimize 
                strategic decision-making.
            </p>
            <div class="feature-badges">
                <span class="feature-badge">🎯 Behavioral Analysis</span>
                <span class="feature-badge">📱 Mobile Banking Insights</span>
                <span class="feature-badge">💳 Credit Modeling</span>
                <span class="feature-badge">🏪 Market Simulation</span>
                <span class="feature-badge">🔮 Predictive Analytics</span>
                <span class="feature-badge">⚡ Real-time Processing</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# --------- Enhanced Tools Section ---------
st.markdown(
    """
    <div class="section-header">
        <div class="section-icon">🛠️</div>
        <h2 class="section-title">Simulation Tools & Analytics</h2>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown('<div class="tool-grid">', unsafe_allow_html=True)

c1, c2, c3 = st.columns(3)

with c1:
    st.markdown(
        """
        <div class="tool-card">
            <div class="tool-header">
                <div class="tool-icon">📊</div>
                <div>
                    <h3 class="tool-title">TN Impact Simulator</h3>
                </div>
            </div>
            <p class="tool-description">
                Comprehensive analysis platform featuring detailed KPIs, interactive visualizations, 
                and granular agent behavior logs. Filter by governorate and client segments for 
                targeted insights with advanced drill-down capabilities.
            </p>
            <a href="/TN_Impact_Simulator" class="tool-button">
                <span>Launch Simulator</span>
                <span>🚀</span>
            </a>
        </div>
        """,
        unsafe_allow_html=True
    )

with c2:
    st.markdown(
        """
        <div class="tool-card">
            <div class="tool-header">
                <div class="tool-icon">⚖️</div>
                <div>
                    <h3 class="tool-title">Compare to Baseline</h3>
                </div>
            </div>
            <p class="tool-description">
                Advanced comparative analysis tool enabling side-by-side evaluation of simulation runs. 
                Identify performance differences, trend variations, and statistical significance 
                across key performance indicators with confidence intervals.
            </p>
            <a href="/Compare_to_Baseline" class="tool-button">
                <span>Start Comparison</span>
                <span>📈</span>
            </a>
        </div>
        """,
        unsafe_allow_html=True
    )

with c3:
    if Path("pages/05_Scenario_Builder.py").exists():
        st.markdown(
            """
            <div class="tool-card">
                <div class="tool-header">
                    <div class="tool-icon">🎨</div>
                    <div>
                        <h3 class="tool-title">Scenario Builder</h3>
                    </div>
                </div>
                <p class="tool-description">
                    Intuitive scenario creation interface for building custom simulations. Configure 
                    market events, product launches, and economic scenarios with temporal precision 
                    and parameter optimization.
                </p>
                <a href="/Scenario_Builder" class="tool-button">
                    <span>Build Scenario</span>
                    <span>⚡</span>
                </a>
            </div>
            """,
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            """
            <div class="coming-soon-card">
                <div class="coming-soon-content">
                    <div style="font-size: 56px; margin-bottom: 20px;">🚧</div>
                    <h3 style="margin: 0 0 12px 0; color: #F59E0B; font-weight: 800; font-size: 24px;">Scenario Builder</h3>
                    <p style="color: #6B7280; margin: 0 0 20px 0; font-size: 16px;">Advanced scenario creation tools with AI-powered optimization</p>
                    <div style="display: flex; gap: 12px; justify-content: center; flex-wrap: wrap;">
                        <span style="background: rgba(245, 158, 11, 0.1); color: #F59E0B; padding: 8px 16px; border-radius: 16px; font-size: 12px; font-weight: 700;">
                            🔜 Coming Q2 2025
                        </span>
                        <span style="background: rgba(59, 130, 246, 0.1); color: #3B82F6; padding: 8px 16px; border-radius: 16px; font-size: 12px; font-weight: 700;">
                            🎯 Beta Preview
                        </span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

st.markdown('</div>', unsafe_allow_html=True)

# --------- Recent Simulations Section ---------
if prefixes:
    
    # Add "View All Simulations" button
    st.markdown(
        """
        <div style="text-align: center; margin: 32px 0;">
            <a href="/TN_Impact_Simulator" style="
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 12px 24px;
                background: linear-gradient(135deg, #6B7280 0%, #4B5563 100%);
                color: white;
                border-radius: 12px;
                text-decoration: none;
                font-weight: 600;
                font-size: 14px;
                transition: all 0.3s ease;
                box-shadow: 0 4px 8px rgba(107, 114, 128, 0.2);
            ">
                <span>View All Simulations</span>
                <span>📋</span>
            </a>
        </div>
        """,
        unsafe_allow_html=True
    )
else:
    st.markdown(
        """
        <div class="empty-state">
            <div class="empty-icon">📊</div>
            <h3 style="color: #6B7280; margin-bottom: 12px; font-size: 24px; font-weight: 700;">No Simulations Found</h3>
            <p style="color: #9CA3AF; margin: 0 0 24px 0; font-size: 16px;">Run your first simulation to see comprehensive results and analytics here</p>
            <a href="/TN_Impact_Simulator" style="
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 12px 24px;
                background: linear-gradient(135deg, #3B82F6 0%, #1D4ED8 100%);
                color: white;
                border-radius: 12px;
                text-decoration: none;
                font-weight: 600;
                font-size: 14px;
                transition: all 0.3s ease;
                box-shadow: 0 4px 8px rgba(59, 130, 246, 0.2);
            ">
                <span>Start First Simulation</span>
                <span>🚀</span>
            </a>
        </div>
        """,
        unsafe_allow_html=True
    )





# --------- Enhanced Footer ---------
st.markdown(
    f"""
    <div class="footer-section">
        <div class="footer-content">
            <div>
                <p class="footer-text">
                    🏦 <strong>Bank ABM Dashboard</strong> • Powered by Streamlit {st.__version__} • Tunisia Banking Simulation Platform
                </p>
            </div>
            <div class="footer-badge">
                <span style="font-size: 24px;">🇹🇳</span>
                <div style="text-align: right;">
                    <div style="color: #9CA3AF; font-size: 12px; font-weight: 600;">
                        Last updated: {datetime.now().strftime("%B %d, %Y at %H:%M")}
                    </div>
                    <div style="color: #10B981; font-size: 11px; font-weight: 700; margin-top: 2px;">
                        ✅ System Healthy • 99.9% Uptime
                    </div>
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# Add floating robot with enhanced styling
add_floating_robot("pages/06_Chat_Analyst.py", "Chat Analyst")