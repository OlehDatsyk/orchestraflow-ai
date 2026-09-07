"""
OrchestraFlow AI - Project Templates
=======================================
Lightweight, non-AI starting structures. Templates only provide skeleton
phases/milestones to seed a new project - they never fabricate completed
work, fake tasks, or invented content. The user (or the agent workflow)
fills in the real substance afterward.
"""

TEMPLATES = {
    "software_mvp": {
        "label": "Software MVP",
        "project_type": "Software",
        "phases": ["Discovery", "Architecture", "Development", "Testing", "Deployment"],
        "milestones": [
            {"title": "Requirements & Discovery Complete", "phase": "Discovery"},
            {"title": "Architecture & Tech Stack Finalized", "phase": "Architecture"},
            {"title": "Core MVP Feature Set Built", "phase": "Development"},
            {"title": "QA & Testing Complete", "phase": "Testing"},
            {"title": "Production Deployment", "phase": "Deployment"},
        ],
    },
    "website_launch": {
        "label": "Website Launch",
        "project_type": "Marketing",
        "phases": ["Planning", "Design", "Build", "Content", "Launch"],
        "milestones": [
            {"title": "Sitemap & Requirements Approved", "phase": "Planning"},
            {"title": "Visual Design Approved", "phase": "Design"},
            {"title": "Site Built & Integrated", "phase": "Build"},
            {"title": "Content Populated", "phase": "Content"},
            {"title": "Site Launched", "phase": "Launch"},
        ],
    },
    "ai_project": {
        "label": "AI Project",
        "project_type": "Research",
        "phases": ["Problem Definition", "Data & Research", "Prototyping", "Evaluation", "Deployment"],
        "milestones": [
            {"title": "Problem & Success Metrics Defined", "phase": "Problem Definition"},
            {"title": "Data Collected & Validated", "phase": "Data & Research"},
            {"title": "Working Prototype", "phase": "Prototyping"},
            {"title": "Evaluation & Benchmarking Complete", "phase": "Evaluation"},
            {"title": "Deployed to Production", "phase": "Deployment"},
        ],
    },
    "marketing_campaign": {
        "label": "Marketing Campaign",
        "project_type": "Marketing",
        "phases": ["Strategy", "Creative", "Execution", "Launch", "Analysis"],
        "milestones": [
            {"title": "Campaign Strategy Approved", "phase": "Strategy"},
            {"title": "Creative Assets Finalized", "phase": "Creative"},
            {"title": "Channels Configured", "phase": "Execution"},
            {"title": "Campaign Live", "phase": "Launch"},
            {"title": "Performance Report Delivered", "phase": "Analysis"},
        ],
    },
    "research_project": {
        "label": "Research Project",
        "project_type": "Research",
        "phases": ["Literature Review", "Methodology", "Data Collection", "Analysis", "Publication"],
        "milestones": [
            {"title": "Literature Review Complete", "phase": "Literature Review"},
            {"title": "Methodology Approved", "phase": "Methodology"},
            {"title": "Data Collection Complete", "phase": "Data Collection"},
            {"title": "Analysis Complete", "phase": "Analysis"},
            {"title": "Findings Published", "phase": "Publication"},
        ],
    },
    "startup_launch": {
        "label": "Startup Launch",
        "project_type": "Business",
        "phases": ["Validation", "Product", "Go-To-Market", "Launch", "Growth"],
        "milestones": [
            {"title": "Idea Validated", "phase": "Validation"},
            {"title": "MVP Product Ready", "phase": "Product"},
            {"title": "Go-To-Market Plan Ready", "phase": "Go-To-Market"},
            {"title": "Public Launch", "phase": "Launch"},
            {"title": "Early Growth Milestones Hit", "phase": "Growth"},
        ],
    },
}
