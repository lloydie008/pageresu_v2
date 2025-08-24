# Overview

This is a LAN-based offline pageant tabulation system built with Flask. The system manages pageant competitions with multiple divisions (male/female), rounds, categories, and contestants. It provides separate interfaces for administrators to manage the competition and judges to score contestants. The system supports flexible scoring modes (by category or by contestant), weighted scoring, automatic result calculation, and export capabilities for results in PDF/CSV formats.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Web Framework
- **Flask**: Core web framework with Blueprint architecture for modular organization
- **Flask-Login**: User authentication and session management
- **Flask-SQLAlchemy**: Database ORM for data modeling and queries
- **Problem Solved**: Provides a lightweight, flexible web framework suitable for LAN deployment
- **Rationale**: Flask's simplicity and modularity make it ideal for a focused tabulation system

## Database Layer
- **SQLAlchemy ORM**: Database abstraction with declarative models
- **SQLite Default**: File-based database for offline operation
- **PostgreSQL Support**: Can be configured via DATABASE_URL environment variable
- **Problem Solved**: Ensures data persistence and relational integrity for competition data
- **Design Pattern**: Repository pattern through ORM models

## Authentication & Authorization
- **Role-based Access Control**: Admin and Judge roles with different permissions
- **Flask-Login Sessions**: Server-side session management
- **Password Hashing**: Werkzeug security for password protection
- **Access Decorators**: Custom decorators (@admin_required, @judge_required) for route protection
- **Problem Solved**: Ensures secure access control between different user types

## Application Structure
- **Blueprint Organization**: Separate blueprints for admin, judge, and auth modules
- **Template Inheritance**: Base template with role-specific extensions
- **Static Assets**: Bootstrap CSS framework with dark theme and custom print styles
- **Problem Solved**: Clean separation of concerns and maintainable codebase

## Scoring System
- **Weighted Scoring**: Categories have configurable percentage weights
- **Flexible Scoring Modes**: By category (all contestants) or by contestant (all categories)
- **Auto-calculation**: Real-time score calculation with ranking
- **Validation**: Client-side and server-side score validation
- **Problem Solved**: Accurate, flexible scoring with multiple judging approaches

## Data Models
- **Hierarchical Structure**: Divisions → Contestants, Rounds → Categories
- **Many-to-Many Relationships**: Rounds can have multiple categories, contestants participate in multiple rounds
- **Audit Trail**: Score submissions and modifications tracked
- **Problem Solved**: Flexible competition structure supporting various pageant formats

## User Interface
- **Responsive Design**: Bootstrap-based responsive layout
- **Dark Theme**: Professional dark theme for better judge experience
- **Print Optimization**: Dedicated print CSS for clean result printouts
- **Interactive Elements**: JavaScript enhancements for scoring interface
- **Problem Solved**: Professional, user-friendly interface for both admin and judge workflows

# External Dependencies

## Frontend Libraries
- **Bootstrap CSS**: UI framework via CDN (bootstrap-agent-dark-theme.min.css)
- **Feather Icons**: Icon library for consistent UI elements
- **JavaScript**: Custom scoring system enhancements

## Python Packages
- **Flask**: Web framework
- **Flask-SQLAlchemy**: Database ORM
- **Flask-Login**: Authentication management  
- **Werkzeug**: Security utilities (password hashing, proxy handling)
- **SQLAlchemy**: Database toolkit and ORM

## Database Options
- **SQLite**: Default embedded database for offline operation
- **PostgreSQL**: Optional production database via DATABASE_URL configuration

## Export Capabilities
- **PDF Generation**: Results export functionality (utils.py references export_to_pdf)
- **CSV Export**: Data export for external analysis (utils.py references export_to_csv)

## Development Dependencies
- **ProxyFix**: Werkzeug middleware for deployment behind reverse proxies
- **Environment Variables**: Configuration through environment variables for deployment flexibility