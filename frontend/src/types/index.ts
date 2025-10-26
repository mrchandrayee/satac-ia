/**
 * TypeScript type definitions for EDG-IA Dashboard
 */

// Authentication types
export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: 'super_admin' | 'admin' | 'operator' | 'viewer';
  is_active: boolean;
  is_verified: boolean;
  mfa_enabled: boolean;
  created_at: string;
  last_login: string;
  permissions: string[];
}

export interface LoginRequest {
  username: string;
  password: string;
  mfa_code?: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  requires_mfa: boolean;
}

export interface MFASetupResponse {
  secret: string;
  qr_code_url: string;
  backup_codes: string[];
}

export interface Session {
  id: string;
  ip_address: string;
  user_agent: string;
  created_at: string;
  last_activity: string;
  expires_at: string;
  mfa_verified: boolean;
}

export interface CreateUserRequest {
  username: string;
  email: string;
  full_name: string;
  role: 'super_admin' | 'admin' | 'operator' | 'viewer';
  password: string;
}

export interface UpdateUserRequest {
  email?: string;
  full_name?: string;
  role?: 'super_admin' | 'admin' | 'operator' | 'viewer';
  is_active?: boolean;
}

export interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  requiresMFA: boolean;
}

// Meter types
export interface Meter {
  meter_id: string;
  serial_number: string;
  manufacturer: string;
  model: string;
  firmware_version: string;
  status: string;
  installation_date: string;
  last_maintenance: string;
  latitude: number;
  longitude: number;
  address: string;
  zone: string;
  max_current: number;
  voltage_rating: number;
  accuracy_class: string;
  communication_type: string;
  created_at: string;
  updated_at: string;
  days_since_maintenance: number;
  communication_quality: number;
  last_reading_time: string;
}

export interface MeterCreateRequest {
  meter_id: string;
  serial_number: string;
  manufacturer: string;
  model: string;
  firmware_version: string;
  latitude: number;
  longitude: number;
  address: string;
  zone: string;
  max_current: number;
  voltage_rating: number;
  accuracy_class: string;
  communication_type: string;
  sim_card_number?: string;
  network_address?: string;
  sampling_rate_seconds?: number;
}

export interface MeterUpdateRequest {
  firmware_version?: string;
  status?: string;
  latitude?: number;
  longitude?: number;
  address?: string;
  zone?: string;
  communication_type?: string;
  sim_card_number?: string;
  network_address?: string;
  sampling_rate_seconds?: number;
  last_maintenance?: string;
  calibration_due_date?: string;
  next_maintenance_date?: string;
}

export interface MeterConfigurationRequest {
  sampling_rate_seconds?: number;
  communication_protocol?: string;
  network_address?: string;
  voltage_threshold_high?: number;
  voltage_threshold_low?: number;
  current_threshold_high?: number;
  tamper_sensitivity?: number;
  transmission_interval_minutes?: number;
  batch_size?: number;
}

export interface MeterSearchRequest {
  search_term?: string;
  zone?: string;
  status?: string;
  manufacturer?: string;
  communication_type?: string;
  limit?: number;
}

export interface MeterListResponse {
  meters: Meter[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface MeterStatus {
  meter_id: string;
  timestamp: string;
  tamper_detected: boolean;
  tamper_type?: string;
  signal_strength: number;
  communication_errors: number;
  last_successful_communication: string;
  battery_level: number;
  internal_temperature: number;
  memory_usage: number;
  diagnostic_flags: Record<string, any>;
  error_codes: string[];
}

export interface MeterHealth {
  meter_id: string;
  health_score: number;
  health_status: string;
  communication_health: number;
  data_quality_health: number;
  hardware_health: number;
  recent_issues: string[];
  recommendations: string[];
  last_assessment: string;
}

export interface MeterMaintenance {
  meter_id: string;
  last_maintenance: string;
  next_maintenance_date: string;
  calibration_due_date: string;
  days_since_maintenance: number;
  days_until_maintenance: number;
  maintenance_priority: string;
  maintenance_history_count: number;
  average_maintenance_interval_days: number;
}

export interface MeterReading {
  id: string;
  meterId: string;
  timestamp: Date;
  activeEnergy: number;
  reactiveEnergy: number;
  voltage: number[];
  current: number[];
  powerFactor: number;
  frequency: number;
  powerQuality: {
    harmonics: Record<string, number>;
    voltageEvents: any[];
  };
  tamperDetected: boolean;
  communicationQuality: number;
}

// Customer types
export interface Customer {
  customer_id: string;
  account_number: string;
  first_name: string;
  last_name: string;
  phone_number?: string;
  email?: string;
  national_id?: string;
  address_line1: string;
  address_line2?: string;
  city: string;
  region: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  customer_type: 'residential' | 'commercial' | 'industrial';
  connection_type: 'single_phase' | 'three_phase';
  tariff_category: string;
  is_active: boolean;
  registration_date: string;
  last_updated: string;
  meter_count: number;
  behavior_segment: 'low_consumer' | 'medium_consumer' | 'high_consumer' | 'premium_consumer';
  avg_monthly_consumption: number;
  payment_method?: string;
  credit_limit?: number;
  billing_cycle?: 'monthly' | 'quarterly' | 'annual';
}

export interface CustomerPreferences {
  customer_id: string;
  preferred_language: string;
  timezone: string;
  sms_enabled: boolean;
  email_enabled: boolean;
  push_enabled: boolean;
  voice_enabled: boolean;
  consumption_alerts: 'immediate' | 'daily' | 'weekly' | 'monthly';
  billing_alerts: 'immediate' | 'daily' | 'weekly' | 'monthly';
  maintenance_alerts: 'immediate' | 'daily' | 'weekly' | 'monthly';
  fraud_alerts: 'immediate' | 'daily' | 'weekly' | 'monthly';
  outage_alerts: 'immediate' | 'daily' | 'weekly' | 'monthly';
  quiet_hours_start?: string;
  quiet_hours_end?: string;
  marketing_consent: boolean;
  data_sharing_consent: boolean;
  high_consumption_threshold?: number;
  unusual_pattern_sensitivity: number;
  created_at: string;
  updated_at: string;
}

export interface CustomerMeterAssignment {
  id: number;
  customer_id: string;
  meter_id: string;
  installation_date: string;
  removal_date?: string;
  is_primary: boolean;
  is_active: boolean;
  installation_location?: string;
  installer_name?: string;
  installation_notes?: string;
}

export interface CustomerSearchRequest {
  search_term?: string;
  customer_type?: 'residential' | 'commercial' | 'industrial';
  region?: string;
  is_active?: boolean;
  limit?: number;
}

export interface CustomerListResponse {
  customers: Customer[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CustomerCreateRequest {
  customer_id: string;
  account_number: string;
  first_name: string;
  last_name: string;
  phone_number?: string;
  email?: string;
  national_id?: string;
  address_line1: string;
  address_line2?: string;
  city: string;
  region: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  customer_type: 'residential' | 'commercial' | 'industrial';
  connection_type: 'single_phase' | 'three_phase';
  tariff_category: string;
  billing_cycle?: 'monthly' | 'quarterly' | 'annual';
  payment_method?: string;
  credit_limit?: number;
}

export interface CustomerUpdateRequest {
  first_name?: string;
  last_name?: string;
  phone_number?: string;
  email?: string;
  address_line1?: string;
  address_line2?: string;
  city?: string;
  region?: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  customer_type?: 'residential' | 'commercial' | 'industrial';
  connection_type?: 'single_phase' | 'three_phase';
  tariff_category?: string;
  billing_cycle?: 'monthly' | 'quarterly' | 'annual';
  payment_method?: string;
  credit_limit?: number;
}

export interface CustomerPreferencesUpdateRequest {
  preferred_language?: string;
  timezone?: string;
  sms_enabled?: boolean;
  email_enabled?: boolean;
  push_enabled?: boolean;
  voice_enabled?: boolean;
  consumption_alerts?: 'immediate' | 'daily' | 'weekly' | 'monthly';
  billing_alerts?: 'immediate' | 'daily' | 'weekly' | 'monthly';
  maintenance_alerts?: 'immediate' | 'daily' | 'weekly' | 'monthly';
  fraud_alerts?: 'immediate' | 'daily' | 'weekly' | 'monthly';
  outage_alerts?: 'immediate' | 'daily' | 'weekly' | 'monthly';
  quiet_hours_start?: string;
  quiet_hours_end?: string;
  marketing_consent?: boolean;
  data_sharing_consent?: boolean;
  high_consumption_threshold?: number;
  unusual_pattern_sensitivity?: number;
}

export interface MeterAssignmentRequest {
  meter_id: string;
  installation_date: string;
  is_primary: boolean;
  installation_location?: string;
  installer_name?: string;
  installation_notes?: string;
}

export interface CustomerConsumptionSummary {
  customer_id: string;
  total_consumption: number;
  average_daily_consumption: number;
  peak_consumption: number;
  consumption_trend: 'increasing' | 'decreasing' | 'stable';
  billing_period_start: string;
  billing_period_end: string;
  estimated_bill: number;
  last_reading_date: string;
}

// Alert types
export interface Alert {
  id: string;
  type: 'fraud' | 'outage' | 'maintenance' | 'consumption' | 'system';
  severity: 'low' | 'medium' | 'high' | 'critical';
  title: string;
  description: string;
  meterId?: string;
  customerId?: string;
  location?: string;
  timestamp: Date;
  status: 'open' | 'acknowledged' | 'resolved' | 'closed';
  assignedTo?: string;
  evidence?: any;
  resolution?: string;
  resolvedAt?: Date;
}

// Fraud detection types
export interface FraudCase {
  id: string;
  meterId: string;
  customerId: string;
  type: 'tampering' | 'bypass' | 'consumption_anomaly' | 'reverse_flow';
  confidence: number;
  detectedAt: Date;
  status: 'investigating' | 'confirmed' | 'false_positive' | 'resolved';
  evidence: {
    anomalyScore: number;
    patterns: string[];
    historicalData: any[];
    images?: string[];
  };
  investigator?: string;
  estimatedLoss?: number;
  recoveredAmount?: number;
  notes?: string;
}

// Maintenance types
export interface MaintenanceTask {
  id: string;
  type: 'preventive' | 'corrective' | 'emergency';
  priority: 'low' | 'medium' | 'high' | 'urgent';
  title: string;
  description: string;
  equipmentId: string;
  equipmentType: string;
  location: string;
  scheduledDate: Date;
  estimatedDuration: number;
  status: 'scheduled' | 'in_progress' | 'completed' | 'cancelled';
  assignedTechnician?: string;
  completedAt?: Date;
  notes?: string;
  cost?: number;
}

export interface EquipmentHealth {
  equipmentId: string;
  equipmentType: string;
  healthScore: number;
  status: 'healthy' | 'warning' | 'critical' | 'failed';
  lastInspection: Date;
  nextMaintenance: Date;
  remainingUsefulLife: number;
  predictedFailureDate?: Date;
  maintenanceHistory: MaintenanceTask[];
  sensors: {
    temperature?: number;
    vibration?: number;
    pressure?: number;
    humidity?: number;
  };
}

// Analytics types
export interface NetworkAnalytics {
  totalMeters: number;
  onlineMeters: number;
  offlineMeters: number;
  networkCoverage: number;
  communicationQuality: number;
  dataLatency: number;
  zoneStatistics: {
    zoneId: string;
    zoneName: string;
    meterCount: number;
    onlineCount: number;
    coverage: number;
  }[];
}

export interface ConsumptionAnalytics {
  totalConsumption: number;
  peakDemand: number;
  averageLoad: number;
  loadFactor: number;
  demandForecast: {
    timestamp: Date;
    predicted: number;
    confidence: number;
  }[];
  consumptionTrends: {
    period: string;
    consumption: number;
    change: number;
  }[];
}

export interface CustomerSegmentation {
  segments: {
    id: string;
    name: string;
    description: string;
    customerCount: number;
    averageConsumption: number;
    characteristics: string[];
  }[];
  behaviorPatterns: {
    pattern: string;
    frequency: number;
    customers: string[];
  }[];
}

// Load Forecasting types
export interface LoadForecastData {
  timestamp: string;
  predicted: number;
  confidence_lower: number;
  confidence_upper: number;
  confidence: number;
}

export interface LoadForecastResponse {
  forecast: LoadForecastData[];
  accuracy: {
    accuracy: number;
    mae: number;
    rmse: number;
    mape?: number;
  };
  generated_at: string;
  horizon_hours: number;
  zone_id?: string;
}

// Customer Segmentation types
export interface CustomerSegment {
  id: string;
  name: string;
  description: string;
  customer_count: number;
  avg_consumption: number;
  characteristics: string[];
  customers: string[];
}

export interface BehaviorPattern {
  pattern: string;
  frequency: number;
  percentage: number;
  description: string;
}

export interface CustomerSegmentationResponse {
  segments: CustomerSegment[];
  behavior_patterns: BehaviorPattern[];
  total_customers: number;
  generated_at: string;
}

// KPI Dashboard types
export interface KPIMetric {
  metric: string;
  value: string;
  target: string;
  status: 'good' | 'needs_attention' | 'unknown';
}

export interface KPISummary {
  overall_status: string;
  key_metrics: KPIMetric[];
  alerts: string[];
  recommendations: string[];
}

export interface NetworkKPIs {
  total_meters: number;
  active_meters: number;
  network_coverage: number;
  communication_quality: number;
  tamper_events: number;
  avg_reading_interval_minutes: number;
  target_coverage: number;
  coverage_status: string;
}

export interface ConsumptionKPIs {
  total_consumption_kwh: number;
  average_consumption_kwh: number;
  peak_demand_kw: number;
  minimum_demand_kw: number;
  consumption_variance: number;
  total_readings: number;
  meters_reporting: number;
  load_factor: number;
}

export interface QualityKPIs {
  total_readings: number;
  data_completeness: number;
  voltage_quality: number;
  average_voltage: number;
  data_availability: number;
  target_availability: number;
  quality_status: string;
}

export interface OperationalKPIs {
  total_alerts: number;
  critical_alerts: number;
  alert_resolution_rate: number;
  avg_resolution_time_hours: number;
  fraud_cases_detected: number;
  confirmed_fraud_cases: number;
  estimated_fraud_loss: number;
  meter_reading_automation: number;
}

export interface KPIReportData {
  report_date: string;
  generated_at: string;
  network_performance: NetworkKPIs;
  consumption_metrics: ConsumptionKPIs;
  data_quality: QualityKPIs;
  operational_efficiency: OperationalKPIs;
  summary: KPISummary;
}

// Dashboard types
export interface DashboardMetrics {
  networkStatus: NetworkAnalytics;
  consumption: ConsumptionAnalytics;
  alerts: {
    total: number;
    critical: number;
    warning: number;
    info: number;
    recent: Alert[];
  };
  fraud: {
    suspiciousActivities: number;
    confirmedCases: number;
    investigationsPending: number;
    recoveredAmount: number;
    recent: FraudCase[];
  };
  maintenance: {
    scheduledTasks: number;
    urgentRepairs: number;
    equipmentHealth: number;
    predictedFailures: number;
    recent: MaintenanceTask[];
  };
}

// API response types
export interface ApiResponse<T = any> {
  data?: T;
  error?: string;
  message?: string;
  pagination?: {
    page: number;
    limit: number;
    total: number;
    totalPages: number;
  };
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: {
    page: number;
    limit: number;
    total: number;
    totalPages: number;
  };
}

// Chart and visualization types
export interface ChartDataPoint {
  x: string | number | Date;
  y: number;
  label?: string;
  color?: string;
}

export interface TimeSeriesData {
  timestamp: Date;
  value: number;
  label?: string;
}

export interface MapMarker {
  id: string;
  latitude: number;
  longitude: number;
  type: 'meter' | 'alert' | 'maintenance';
  status: string;
  title: string;
  description?: string;
  data?: any;
}

// Form types
export interface FormField {
  name: string;
  label: string;
  type: 'text' | 'email' | 'password' | 'number' | 'select' | 'textarea' | 'checkbox' | 'date';
  required?: boolean;
  placeholder?: string;
  options?: { value: string; label: string }[];
  validation?: {
    min?: number;
    max?: number;
    pattern?: string;
    message?: string;
  };
}

// Notification types
export interface Notification {
  id: string;
  type: 'info' | 'success' | 'warning' | 'error';
  title: string;
  message: string;
  timestamp: Date;
  read: boolean;
  actionUrl?: string;
  actionLabel?: string;
}

// Meter Data API types
export interface SubmitMeterDataRequest {
  meter_id: string;
  encrypted_data: string;
  signature: string;
  timestamp: string;
  nonce: string;
}

export interface SubmitMeterDataBatchRequest {
  batch_id: string;
  meter_data: SubmitMeterDataRequest[];
  batch_timestamp: string;
}

export interface MeterDataResponse {
  success: boolean;
  message: string;
  processed_count: number;
  failed_count: number;
  batch_id: string;
  errors: any[];
}

export interface GetMeterLatestReadingsResponse {
  [key: string]: any; // The API docs show "string" as example, but likely returns meter reading data
}

export interface GetMeterHealthResponse {
  [key: string]: any; // The API docs show "string" as example, but likely returns health score
}

export interface GetSystemStatisticsResponse {
  [key: string]: any; // The API docs show "string" as example, but likely returns statistics data
}

export interface SubmitEncryptedMeterDataRequest {
  additionalProp1: any; // The API docs show this as additional properties
}

export interface HealthCheckResponse {
  [key: string]: any; // Health check response
}