# Project Architecture Overview

```
curated-rss-feeds1/
├── app/                            # Main application directory
│   ├── api/                        # API layer with routes and dependencies
│   ├── config.py                   # Application configuration
│   ├── core/                       # Core business logic and utilities
│   ├── coreAgents/                 # AI/ML agents implementation
│   │   ├── Agents/                 # Custom agent implementations
│   │   ├── memory/                 # Agent memory management
│   │   ├── protocols/             # Communication protocols
│   │   └── tools/                 # Agent tools and utilities
│   ├── db/                         # Database layer
│   │   ├── models/                # Database models/schemas
│   │   └── repositories/          # Data access layer
│   ├── langchain/                  # LangChain integration
│   │   ├── chains/                # Custom LangChain pipelines
│   │   ├── graphs/                # Knowledge graphs
│   │   └── prompts/               # LLM prompts templates
│   ├── services/                   # Business services layer
│   │   ├── curated_rss_services/  # RSS feed processing
│   │   ├── elasticsearch/         # Elasticsearch service
│   │   ├── neo4j/                 # Neo4j graph database service
│   │   ├── postgres/              # PostgreSQL service
│   │   ├── qdrant/               # Vector database service
│   │   └── redis/                # Caching service
│   ├── utils/                     # Utility functions and helpers
│   ├── v1/                        # API v1 endpoints and schemas
│   └── workers/                   # Background task workers (Celery)
│
├── ci/                            # Continuous Integration/Deployment
│   └── jenkins/                   # Jenkins CI/CD configuration
│
├── docs/                          # Documentation
│   ├── api/                       # API documentation
│   └── infrastructure/            # Infrastructure setup guides
│
├── k8s/                          # Kubernetes configurations
│   ├── base/                     # Base Kubernetes manifests
│   └── overlays/                 # Environment-specific overlays
│       ├── dev/
│       ├── staging/
│       └── production/
│
├── migrations/                    # Database migration scripts
│
├── terraform/                     # Infrastructure as Code
│   ├── environments/             # Environment-specific configs
│   └── modules/                  # Reusable Terraform modules
│
├── tests/                        # Test suite
│   ├── test_api/                # API tests
│   ├── test_db/                 # Database tests
│   └── test_services/           # Service layer tests
│
├── docker-compose.yml            # Local development setup
├── Dockerfile                    # Application container definition
├── requirements.txt              # Python dependencies
└── pyproject.toml               # Project metadata and build config
```

## Component Descriptions

### Application Layer (`app/`)
- **API**: FastAPI routes and endpoint definitions
- **Core**: Essential business logic and application fundamentals
- **CoreAgents**: AI/ML agent implementation for intelligent processing
- **DB**: Database models, migrations, and data access layer
- **LangChain**: Language model integration and processing pipelines
- **Services**: Modular business services for different functionalities

### Infrastructure (`ci/, k8s/, terraform/`)
- **CI/Jenkins**: Continuous Integration and Deployment pipelines
- **Kubernetes**: Container orchestration and deployment configurations
- **Terraform**: Infrastructure as Code for cloud resource management

### Data Storage
- **PostgreSQL**: Primary relational database
- **Neo4j**: Graph database for complex relationships
- **Elasticsearch**: Full-text search and analytics
- **Redis**: Caching and temporary data storage
- **Qdrant**: Vector database for similarity search

### RSS Processing (`app/services/curated_rss_services/`)
- Custom RSS feed processing and curation
- Feed filtering and content analysis
- Automated content aggregation

### Background Processing (`app/workers/`)
- Celery workers for asynchronous tasks
- Background job processing
- Task scheduling and management

### Development and Testing
- **Docker**: Containerized development environment
- **Tests**: Comprehensive test suite for all components
- **Migrations**: Database schema version control

## Architecture Highlights

1. **Microservices Architecture**
   - Modular services with clear boundaries
   - Container-based deployment
   - Kubernetes orchestration

2. **Data Layer**
   - Multiple specialized databases
   - Clear data access patterns
   - Efficient caching strategy

3. **AI/ML Integration**
   - LangChain for NLP tasks
   - Custom agents for intelligent processing
   - Vector search capabilities

4. **DevOps**
   - CI/CD automation
   - Infrastructure as Code
   - Environment-specific configurations