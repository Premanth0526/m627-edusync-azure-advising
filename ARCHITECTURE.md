# EduSync architecture notes

## Intended logical architecture

```text
Student / Advisor / Department Admin
                 |
            HTTPS browser
                 |
      Azure App Service (Flask)
       |          |          |
       |          |          +--> Microsoft Entra ID (planned SSO)
       |          +-------------> Azure Key Vault (planned secrets)
       |
       +--> Azure Cosmos DB (planned document persistence,
       |                    partitioning and _etag concurrency)
       +--> Azure Blob Storage (optional advising documents,
       |                       private container + time-limited SAS)
       +--> Application Insights / Azure Monitor (planned telemetry)
```

## Implemented in this repository

- Flask presentation and application routes.
- Student, advisor and administrator role separation.
- SQLite persistence for local demonstration.
- Transactional single-slot booking with a version check.
- Basic tests and CI workflow.

## Cloud integration boundary

The Bicep file is a starting point for creating App Service, Cosmos DB and Storage resources. It does not configure Entra ID, Key Vault, Blob SAS workflows, Application Insights, alert rules, or a Cosmos DB data-access adapter. Those need explicit implementation and validation. The app deliberately does not pretend that a local SQLite database is Cosmos DB.
