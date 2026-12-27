# Dellivery NDR Rescue 🚚

**An AI-powered delivery recovery system that helps businesses save failed Cash on Delivery (COD) orders through automated customer conversations.**

## 📌 What is Dellivery NDR Rescue?

Imagine a delivery agent reaches a customer's house, but nobody answers the door.

Normally, the delivery is marked as failed. The company might have to attempt delivery again, spend more money, or eventually return the package to the seller.

**Dellivery NDR Rescue prevents this from happening whenever possible.**

It detects failed delivery attempts, contacts customers through a WhatsApp-style chat interface, understands their responses using AI, and helps resolve the delivery issue automatically.

For example:

1. A delivery attempt fails because the customer is unavailable.
2. Our system detects the failed delivery from the Dellivery TMS.
3. The AI agent contacts the customer.
4. The customer replies: "Kal shaam ko bhej do" (Deliver it tomorrow evening).
5. The system understands the message and checks whether the requested date is valid.
6. The customer confirms the new delivery schedule.
7. The system updates the delivery information in the TMS.
8. The operations dashboard reflects the successful recovery.

The entire process happens automatically, with human operators available whenever intervention is needed.

---

## 🎯 Key Features

### 1. Multilingual AI Conversations
- Supports English, Hindi, Hinglish, and Tamil.
- Understands natural customer messages instead of requiring predefined commands.
- Detects the customer's language automatically.
- Supports language switching during conversations.
- Uses structured AI responses and deterministic rules to avoid incorrect actions.

### 2. Automatic Delivery Issue Resolution
Handles common delivery problems such as:
- Customer unavailable.
- Customer requesting another delivery date.
- Incorrect delivery address.
- Customer providing a corrected address.
- Customer refusing the order.
- Customer claiming they never placed the order.

### 3. Smart Business Rule Validation

The system checks every customer request before making changes.

- Rescheduling is allowed only between today and the next three days (IST).
- Sundays are not allowed for rescheduling.
- Only morning, afternoon, and evening delivery slots are accepted.
- New addresses are validated against the TMS pincode service.
- The system never promises refunds, discounts, or free delivery.
- Customers can opt out using STOP.

### 4. Reliable TMS Integration

The system communicates with the Dellivery Transportation Management System (TMS).

It can:
- Fetch failed delivery events.
- Retrieve shipment information.
- Validate pincodes.
- Update delivery schedules and addresses.
- Record customer opt-outs.
- Verify whether an update actually succeeded.

**What happens if an API request fails?**

Suppose our system updates a delivery, but the TMS response gets lost.

Sending the same update again could create duplicate operations.

To prevent this, we:
- Generate a unique idempotency key for every operation.
- Save the operation before sending the request.
- Check the actual shipment status when a response is lost.
- Retry only after verifying that the previous operation did not succeed.

This ensures reliable updates without accidental duplicate operations.

### 5. Operations Dashboard

A centralized dashboard allows operations teams to monitor and manage deliveries.

Features include:
- Live delivery recovery statistics.
- Shipment status and failure breakdowns.
- Individual shipment details.
- Customer conversation history.
- Write-back operation tracking.
- Shipment timelines and audit logs.
- Human takeover functionality.

### 6. Human Takeover

Not every customer issue can be resolved automatically.

When an operator takes control:
- AI replies are immediately paused.
- Pending automated reminders are cancelled.
- The operator can communicate directly with the customer.
- The conversation remains available for tracking and auditing.

### 7. Automated Reminders

If a customer does not respond:
- The system schedules a database-backed reminder.
- Only one reminder is sent per conversation.
- If the customer remains unresponsive, the issue is escalated to the operations team.

---

## 🏗️ System Architecture

Here is how the complete system works:

```text
          DELLIVERY TMS
                |
                v
       Failed Delivery Events
                |
                v
        Event Ingestion
        (Detect & Deduplicate)
                |
                v
       AI Conversation Engine
                |
         +------+------+
         |             |
         v             v
   Language        Customer Intent
   Detection       Understanding
         |             |
         +------+------+
                |
                v
       Business Rule Validation
                |
                v
       Customer Confirmation
                |
                v
       Idempotent TMS Write-Back
                |
                v
       Shipment Status Updated
                |
                v
       Operations Dashboard
```

The customer chat interface is separate from the AI conversation engine. This makes it easier to integrate other messaging platforms in the future, such as WhatsApp Business API, Telegram, or Twilio.

---

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| UI Analytics | Recharts |
| Backend | Python, FastAPI |
| Database | SQLite / PostgreSQL |
| ORM | SQLAlchemy |
| AI Integration | OpenAI / Google Gemini |
| API Communication | REST APIs, HTTPX |
| Validation | Pydantic |
| Testing | Pytest |
| Deployment | Docker, Docker Compose |

---

## 📂 Project Structure

```text
delliveryndrrescue/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   │
│   │   ├── ingestion.py
│   │   ├── tms_client.py
│   │   ├── writeback.py
│   │   │
│   │   ├── language.py
│   │   ├── llm_service.py
│   │   ├
