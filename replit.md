# 藥塵煉藥指南 (Medicine Guide System)

## Overview

This is a Flask-based web application that provides a searchable catalog of traditional Chinese medicine information by connecting to a Google Drive repository of medicine images and data. Users can search for medicines by organ systems, diseases, or medicine names, and view detailed information with images stored in Google Drive.

The application is designed for deployment on Replit with HTTPS enforcement and uses both Google Drive API and direct access methods to retrieve medicine information and images.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture

**Technology Stack:**
- Bootstrap 5 with dark theme (via Replit CDN)
- Font Awesome icons
- Lightbox2 for image galleries
- Vanilla JavaScript for interactions

**Key Components:**
- Template-based UI using Jinja2
- Responsive design with mobile-first approach
- Multi-language support (Traditional Chinese with simplified Chinese conversion using OpenCC)
- Client-side form validation and error handling

**Design Patterns:**
- Base template inheritance for consistent layout
- Progressive image loading with multiple fallback sources
- Smooth scrolling with fixed navigation offset handling

### Backend Architecture

**Framework:** Flask 3.1.0

**Core Services:**
1. **GoogleDriveService** - Full API integration with service account authentication
2. **DirectDriveService** - Fallback service for direct public folder access without API

**Request Flow:**
1. HTTPS enforcement middleware (`ProxyFix` + `before_request` hook)
2. Route handling with session management
3. Google Drive service layer (API or direct access)
4. Template rendering with Traditional/Simplified Chinese conversion
5. Response with proper HTTPS URLs

**Key Architectural Decisions:**

**HTTPS Enforcement:**
- Problem: Replit deployment requires handling proxy headers and enforcing HTTPS
- Solution: `ProxyFix` middleware to trust proxy headers + custom `before_request` hook
- Rationale: Ensures all production traffic uses HTTPS while allowing local development
- Pros: Security compliance, SEO benefits
- Cons: Additional configuration complexity

**Dual Drive Access Strategy:**
- Problem: Google Drive API authentication may fail or be unavailable
- Solution: Implemented both `GoogleDriveService` (full API) and `DirectDriveService` (public access)
- Alternatives: API-only or direct-only approaches
- Pros: High availability, graceful degradation
- Cons: Code duplication, maintenance overhead

**Traditional/Simplified Chinese Support:**
- Problem: Need to support both character sets for broader accessibility
- Solution: OpenCC library for runtime conversion
- Pros: Single source of truth, dynamic conversion
- Cons: Runtime overhead for conversion

### Data Storage

**Primary Storage:** Google Drive
- Root folder ID: `1e7LqFZ83zNwg9KBfpeuzQycghm6F4OmN`
- Hierarchical folder structure: Organs/Diseases → Medicine Categories → Individual Medicine Images
- File naming convention includes medicine properties and usage descriptions

**Session Storage:**
- Flask sessions with secret key from environment variable
- Used for user state management (though minimal in current implementation)

**No Database:** 
- Application currently does not use a traditional database
- All data retrieved directly from Google Drive on-demand
- Note: While Drizzle and psycopg2-binary are in requirements.txt, they are not currently implemented in the codebase

### Authentication & Authorization

**Google Drive Authentication:**
- Service Account credentials via JSON in `GOOGLE_DRIVE_CREDENTIALS` environment variable
- Read-only scope: `https://www.googleapis.com/auth/drive.readonly`
- Fallback to direct public folder access if API authentication fails

**User Authentication:**
- Dependencies installed (flask-login, flask-wtf) but not implemented
- Application currently operates as public read-only access
- Future-ready for user authentication features

## External Dependencies

### Third-Party Services

**Google Drive API:**
- Purpose: Primary data source for medicine images and folder structure
- Authentication: Service account with JSON credentials
- Scope: Read-only access
- SDK: google-api-python-client 2.167.0

### APIs & Libraries

**Core Dependencies:**
- `Flask 3.1.0` - Web framework
- `Werkzeug 3.1.3` - WSGI utilities and proxy handling
- `google-auth 2.39.0` - Google authentication
- `google-api-python-client 2.167.0` - Google Drive API client
- `opencc-python-reimplemented 0.1.7` - Chinese character conversion
- `requests 2.32.3` - HTTP client for direct Drive access

**Frontend CDN Resources:**
- Bootstrap 5 (Replit dark theme)
- Font Awesome 6.4.0
- Lightbox2 2.11.3

**Production Server:**
- `gunicorn 23.0.0` - WSGI HTTP server

**Future/Unused Dependencies:**
- `psycopg2-binary 2.9.10` - PostgreSQL adapter (not currently used)
- `flask-sqlalchemy 3.1.1` - ORM (not currently used)
- `flask-login 0.6.3` - User session management (not currently used)
- `flask-wtf 1.2.2` - Form handling (not currently used)

### Environment Configuration

**Required Environment Variables:**
- `SESSION_SECRET` - Flask session encryption key
- `GOOGLE_DRIVE_CREDENTIALS` - Service account JSON or folder ID

**Optional Configurations:**
- Development mode detection via hostname (localhost, 127.0.0.1)
- HTTPS enforcement disabled for local development

### Deployment Platform

**Target Platform:** Replit
- Proxy header handling via `ProxyFix`
- HTTPS upgrade enforcement
- Static file serving via CDN references