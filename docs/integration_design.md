# Integration Design

How this agent plugs into an existing booking platform. No code, design only.

## Flow

```mermaid
flowchart LR
    A[Booking Platform] -->|POST /calls/start| B[Voice Agent Service]
    B -->|Twilio/Exotel call| C[Customer Phone]
    C -->|Key press + speech| D[Telephony Webhook]
    D --> B
    B --> E[LangGraph: Calling, Detail, Decision]
    E --> F[(PostgreSQL)]
    E --> G[(MongoDB)]
    E -->|POST /visits/update webhook| A
    E -->|Urgent or unclear| H[Human Support Queue]