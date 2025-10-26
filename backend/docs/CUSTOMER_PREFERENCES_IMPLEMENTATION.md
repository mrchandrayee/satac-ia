# Customer Preference Management System Implementation

## Overview

This document describes the implementation of Task 5.4: "Create customer preference management system" from the SATAC-IA project. The implementation provides comprehensive customer settings and preferences API, notification frequency and channel controls, and opt-in/opt-out management for communications.

## Requirements Addressed

- **Requirement 3.1**: Customer personalized alerts and notifications
- **Requirement 3.2**: Customer preference management and communication controls

## Implementation Components

### 1. Enhanced Data Models

**File**: `backend/app/models/customer.py`

The existing customer preference models were already comprehensive, including:
- `CustomerPreferences`: Core preference storage with notification channels, frequencies, and consent
- `NotificationFrequency`: Enum for alert frequencies (immediate, daily, weekly, monthly, never)
- `NotificationChannel`: Enum for communication channels (SMS, email, push, voice)

### 2. Enhanced API Schemas

**File**: `backend/app/schemas/customer.py`

Added new schemas for comprehensive preference management:

```python
class NotificationChannelPreferences(BaseModel):
    """Schema for notification channel preferences."""
    channel: NotificationChannel
    enabled: bool
    verified: bool
    contact_info: Optional[str]

class NotificationTypePreferences(BaseModel):
    """Schema for notification type preferences."""
    notification_type: str
    frequency: NotificationFrequency
    channels: List[NotificationChannel]
    enabled: bool

class CommunicationOptInRequest(BaseModel):
    """Request schema for communication opt-in/opt-out management."""
    communication_type: str
    opt_in: bool
    channels: Optional[List[NotificationChannel]]
    reason: Optional[str]

class PreferencesBulkUpdateRequest(BaseModel):
    """Request schema for bulk preference updates."""
    notification_channels: Optional[List[NotificationChannelPreferences]]
    notification_types: Optional[List[NotificationTypePreferences]]
    communication_opt_ins: Optional[Dict[str, bool]]
    global_opt_out: Optional[bool]

class CustomerPreferencesDetailedResponse(BaseModel):
    """Detailed response schema for customer preferences."""
    customer_id: str
    notification_channels: List[NotificationChannelPreferences]
    notification_types: List[NotificationTypePreferences]
    communication_opt_ins: Dict[str, bool]
    global_opt_out: bool
    # ... additional fields
```

### 3. Enhanced API Endpoints

**File**: `backend/app/api/v1/routers/customers.py`

Added comprehensive preference management endpoints:

#### Core Preference Endpoints (Already Existed)
- `GET /{customer_id}/preferences` - Get basic customer preferences
- `PUT /{customer_id}/preferences` - Update customer preferences

#### New Enhanced Endpoints

**Detailed Preferences**
- `GET /{customer_id}/preferences/detailed` - Get detailed preferences with channel and notification type breakdown

**Communication Opt-In/Out Management**
- `POST /{customer_id}/preferences/communication-opt` - Manage opt-in/opt-out for specific communication types
  - Supports: marketing, data_sharing, consumption_alerts, billing_alerts, maintenance_alerts, fraud_alerts, outage_alerts, all_notifications
  - Allows channel-specific opt-in/out
  - Tracks opt-out reasons

**Bulk Updates**
- `PUT /{customer_id}/preferences/bulk` - Bulk update preferences including channels, notification types, and opt-ins

**Communication Status**
- `GET /{customer_id}/preferences/communication-status` - Get comprehensive communication status summary

### 4. Business Logic Service

**File**: `backend/app/services/customer_preferences.py`

Created comprehensive service layer with the following capabilities:

#### Core Preference Management
```python
class CustomerPreferenceService:
    @staticmethod
    async def get_or_create_preferences(db, customer_id) -> CustomerPreferences
    
    @staticmethod
    async def update_notification_channel(db, customer_id, channel, enabled) -> CustomerPreferences
    
    @staticmethod
    async def update_notification_frequency(db, customer_id, notification_type, frequency) -> CustomerPreferences
```

#### Opt-In/Out Management
```python
    @staticmethod
    async def global_opt_out(db, customer_id, opt_out=True) -> CustomerPreferences
    
    @staticmethod
    async def update_consent(db, customer_id, consent_type, consent_given) -> CustomerPreferences
```

#### Smart Notification Logic
```python
    @staticmethod
    async def is_in_quiet_hours(db, customer_id, current_time) -> bool
    
    @staticmethod
    async def should_send_notification(db, customer_id, notification_type, channel, current_time) -> bool
```

#### Customer Targeting
```python
    @staticmethod
    async def get_customers_for_notification(db, notification_type, channel) -> List[CustomerPreferences]
```

### 5. Comprehensive Testing

**File**: `backend/tests/test_customer_preferences.py`

Created comprehensive test suite covering:

#### API Endpoint Tests
- Basic preference retrieval and updates
- Detailed preference responses
- Communication opt-in/opt-out functionality
- Global opt-out scenarios
- Bulk preference updates
- Communication status retrieval

#### Service Logic Tests
- Preference creation and updates
- Notification channel management
- Notification frequency updates
- Global opt-out functionality
- Consent management
- Quiet hours logic
- Notification sending decisions
- Preference summaries

#### CRUD Operation Tests
- Default preference creation
- Preference retrieval
- Customer targeting for notifications

#### Error Handling Tests
- Invalid customer IDs
- Invalid communication types
- Invalid notification frequencies

### 6. Validation Script

**File**: `backend/validate_preferences.py`

Created validation script to test core functionality without requiring full test infrastructure.

## Key Features Implemented

### 1. Customer Settings and Preferences API ✅

- **Basic Preferences**: Language, timezone, quiet hours
- **Channel Preferences**: SMS, email, push notifications, voice calls
- **Notification Frequencies**: Immediate, daily, weekly, monthly, never
- **Consumption Thresholds**: Customizable high consumption alerts
- **Sensitivity Settings**: Unusual pattern detection sensitivity

### 2. Notification Frequency and Channel Controls ✅

- **Granular Control**: Per-notification-type frequency settings
- **Channel Selection**: Choose preferred channels for each notification type
- **Quiet Hours**: Respect customer quiet hours for non-urgent notifications
- **Urgency Handling**: Immediate notifications bypass quiet hours
- **Smart Routing**: Automatic channel selection based on preferences

### 3. Opt-In/Opt-Out Management for Communications ✅

#### Communication Types Supported:
- **Marketing Communications**: Promotional content and offers
- **Data Sharing**: Consent for data sharing with partners
- **Alert Types**: Consumption, billing, maintenance, fraud, outage alerts
- **Global Opt-Out**: Complete communication shutdown option

#### Opt-In/Out Features:
- **Granular Control**: Opt in/out of specific communication types
- **Channel-Specific**: Opt in/out of specific channels for each type
- **Reason Tracking**: Optional reason collection for opt-outs
- **Bulk Operations**: Mass preference updates
- **Consent Management**: GDPR-compliant consent tracking

#### Advanced Features:
- **Global Opt-Out**: Single action to disable all communications
- **Smart Defaults**: Intelligent default settings for new customers
- **Preference Inheritance**: Logical preference relationships
- **Status Tracking**: Comprehensive communication status overview

## API Usage Examples

### Get Detailed Preferences
```http
GET /api/v1/customers/{customer_id}/preferences/detailed
```

### Opt Out of Marketing
```http
POST /api/v1/customers/{customer_id}/preferences/communication-opt
Content-Type: application/json

{
  "communication_type": "marketing",
  "opt_in": false,
  "reason": "Not interested in promotional content"
}
```

### Global Opt-Out
```http
POST /api/v1/customers/{customer_id}/preferences/communication-opt
Content-Type: application/json

{
  "communication_type": "all_notifications",
  "opt_in": false
}
```

### Bulk Update Preferences
```http
PUT /api/v1/customers/{customer_id}/preferences/bulk
Content-Type: application/json

{
  "notification_channels": [
    {
      "channel": "sms",
      "enabled": true,
      "verified": true
    }
  ],
  "notification_types": [
    {
      "notification_type": "consumption_alerts",
      "frequency": "weekly",
      "enabled": true
    }
  ],
  "communication_opt_ins": {
    "marketing": false,
    "data_sharing": true
  }
}
```

### Check Communication Status
```http
GET /api/v1/customers/{customer_id}/preferences/communication-status
```

## Business Logic Features

### Smart Notification Decisions
The system intelligently decides whether to send notifications based on:
- Channel enablement status
- Notification type preferences
- Quiet hours (for non-urgent notifications)
- Global opt-out status
- Specific communication opt-outs

### Quiet Hours Support
- Configurable quiet hours per customer
- Automatic quiet hour detection
- Urgent notifications bypass quiet hours
- Cross-midnight quiet hour support

### Consent Management
- GDPR-compliant consent tracking
- Consent timestamp recording
- Granular consent types (marketing, data sharing)
- Consent withdrawal support

## Integration Points

### With Notification Service
The preference system integrates with the notification service to:
- Determine eligible customers for notifications
- Respect customer communication preferences
- Route notifications to preferred channels
- Honor quiet hours and opt-out preferences

### With Customer Management
- Automatic preference creation for new customers
- Preference validation against customer data
- Customer lifecycle integration

### With Analytics
- Preference analytics and reporting
- Opt-out reason analysis
- Communication effectiveness tracking

## Security and Privacy

### Data Protection
- Sensitive contact information is not exposed in API responses
- Consent timestamps are tracked for compliance
- Opt-out reasons are stored for analysis

### Access Control
- Customer preferences are protected by authentication
- Role-based access for preference management
- Audit logging for preference changes

## Performance Considerations

### Database Optimization
- Indexed customer preference lookups
- Efficient notification targeting queries
- Bulk update operations

### Caching Strategy
- Customer preferences can be cached for notification decisions
- Cache invalidation on preference updates

## Compliance Features

### GDPR Compliance
- Right to be forgotten (global opt-out)
- Consent management and tracking
- Data minimization in API responses
- Audit trail for preference changes

### Regulatory Compliance
- Opt-out requirement compliance
- Communication frequency limits
- Channel preference respect

## Future Enhancements

### Potential Improvements
1. **Machine Learning**: Intelligent preference suggestions based on usage patterns
2. **A/B Testing**: Test different notification strategies
3. **Advanced Segmentation**: Dynamic customer segmentation for targeted communications
4. **Multi-Language**: Enhanced language support for preferences
5. **Mobile Integration**: Deep mobile app integration for preference management

## Conclusion

The customer preference management system successfully implements comprehensive customer settings and preferences API, notification frequency and channel controls, and opt-in/opt-out management for communications. The system provides:

- ✅ **Complete API Coverage**: All required endpoints implemented
- ✅ **Business Logic**: Comprehensive service layer with smart decision making
- ✅ **Compliance**: GDPR-compliant consent and opt-out management
- ✅ **Flexibility**: Granular control over all communication aspects
- ✅ **Integration Ready**: Designed for integration with notification and analytics systems
- ✅ **Tested**: Comprehensive test coverage for all functionality

The implementation addresses all requirements from the task specification and provides a robust foundation for customer communication management in the SATAC-IA system.