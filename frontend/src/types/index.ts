/**
 * TypeScript type definitions for EDG-IA Dashboard
 */

// Authentication types
export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: 'super_admin' | 'system_admin' | 'network_operator' | 'maintenance_technician' | 'customer_service' | 'analyst' | 'viewer';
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
  role: 'super_admin' | 'system_admin' | 'network_operator' | 'maintenance_technician' | 'customer_service' | 'analyst' | 'viewer';
  password: string;
}

export interface UpdateUserRequest {
  email?: string;
  full_name?: string;
  role?: 'super_admin' | 'system_admin' | 'network_operator' | 'maintenance_technician' | 'customer_service' | 'analyst' | 'viewer';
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
  alert_id: string;
  alert_type: 'fraud_detection' | 'maintenance' | 'consumption_anomaly' | 'system_error' | 'tamper_detection';
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: 'open' | 'acknowledged' | 'investigating' | 'resolved' | 'closed';
  meter_id?: string;
  customer_id?: string;
  source_system: string;
  title: string;
  description: string;
  details?: Record<string, any>;
  confidence_score?: number;
  model_version?: string;
  detection_algorithm?: string;
  evidence_data?: Record<string, any>;
  context_data?: Record<string, any>;
  latitude?: number;
  longitude?: number;
  location_description?: string;
  detected_at: string;
  first_occurrence: string;
  last_occurrence?: string;
  occurrence_count: number;
  assigned_to?: string;
  assigned_at?: string;
  acknowledged_by?: string;
  acknowledged_at?: string;
  resolved_by?: string;
  resolved_at?: string;
  priority_score: number;
  escalation_level: number;
  created_at: string;
  updated_at: string;
  evidence_count: number;
  investigation_progress?: string;
}

export interface AlertCreateRequest {
  alert_type: 'fraud_detection' | 'maintenance' | 'consumption_anomaly' | 'system_error' | 'tamper_detection';
  severity: 'low' | 'medium' | 'high' | 'critical';
  meter_id?: string;
  customer_id?: string;
  source_system?: string;
  title: string;
  description: string;
  details?: Record<string, any>;
  confidence_score?: number;
  model_version?: string;
  detection_algorithm?: string;
  evidence_data?: Record<string, any>;
  context_data?: Record<string, any>;
  latitude?: number;
  longitude?: number;
  location_description?: string;
  detected_at?: string;
  first_occurrence?: string;
  priority_score?: number;
  send_notifications?: boolean;
}

export interface AlertUpdateRequest {
  status?: 'open' | 'acknowledged' | 'investigating' | 'resolved' | 'closed';
  assigned_to?: string;
  resolution_notes?: string;
  priority_score?: number;
  escalation_level?: number;
  investigation_notes?: string;
}

export interface AlertSearchRequest {
  search_term?: string;
  alert_type?: string;
  severity?: string;
  status?: string;
  limit?: number;
}

export interface AlertAssignRequest {
  assigned_to: string;
  assignment_notes?: string;
}

export interface AlertInvestigateRequest {
  investigator_id: string;
  initial_notes?: string;
  evidence_items?: {
    evidence_type: string;
    evidence_data: Record<string, any>;
    description: string;
  }[];
}

export interface AlertResolveRequest {
  resolution: string;
  resolution_notes?: string;
  resolved_by: string;
  notify_assignee?: boolean;
}

export interface AlertEvidence {
  id: number;
  alert_id: string;
  meter_id?: string;
  fraud_type?: 'meter_bypass' | 'tamper_detection' | 'consumption_anomaly' | 'reverse_flow';
  fraud_confidence?: number;
  evidence_type: string;
  evidence_description: string;
  evidence_data?: Record<string, any>;
  baseline_data?: Record<string, any>;
  anomaly_data?: Record<string, any>;
  statistical_analysis?: Record<string, any>;
  pattern_type?: string;
  pattern_duration?: number;
  pattern_frequency?: number;
  estimated_loss_kwh?: number;
  estimated_loss_amount?: number;
  impact_period_start?: string;
  impact_period_end?: string;
  detection_method?: string;
  model_version?: string;
  detection_timestamp: string;
  is_verified: boolean;
  verified_by?: string;
  verified_at?: string;
  verification_notes?: string;
  created_at: string;
  updated_at: string;
}

export interface AlertEvidenceCreateRequest {
  meter_id?: string;
  fraud_type?: 'meter_bypass' | 'tamper_detection' | 'consumption_anomaly' | 'reverse_flow';
  fraud_confidence?: number;
  evidence_type: string;
  evidence_description: string;
  evidence_data?: Record<string, any>;
  baseline_data?: Record<string, any>;
  anomaly_data?: Record<string, any>;
  statistical_analysis?: Record<string, any>;
  pattern_type?: string;
  pattern_duration?: number;
  pattern_frequency?: number;
  estimated_loss_kwh?: number;
  estimated_loss_amount?: number;
  impact_period_start?: string;
  impact_period_end?: string;
  detection_method?: string;
  model_version?: string;
}

export interface AlertListResponse {
  alerts: Alert[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AlertDashboardSummary {
  total_alerts: number;
  open_alerts: number;
  critical_alerts: number;
  alerts_by_type: Record<string, number>;
  alerts_by_severity: Record<string, number>;
  alerts_by_status: Record<string, number>;
  recent_alerts: Alert[];
  pending_escalations: Alert[];
  average_resolution_time: number;
  resolution_rate: number;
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

// Fraud Detection API types
export interface FraudAnalysisRequest {
  meter_id: string;
  start_time: string;
  end_time: string;
  include_baseline: boolean;
}

export interface FraudAnalysisResponse {
  meter_id: string;
  processing_timestamp: string;
  processing_time_seconds: number;
  data_points_processed: number;
  baseline_available: boolean;
  anomaly_detection: Record<string, any>;
  fraud_classification: Record<string, any>;
  evidence_collection: Record<string, any>;
  alert_generation: Record<string, any>;
  recommendations: string[];
}

export interface BatchFraudAnalysisRequest {
  meter_ids: string[];
  time_range_hours: number;
  async_processing: boolean;
}

export interface BatchFraudAnalysisResponse {
  batch_id: string;
  status: string;
  message: string;
  meters_requested: number;
  meters_processed: number;
  processing_errors: number;
  total_anomalies: number;
  total_fraud_cases: number;
  total_alerts: number;
  processing_started_at: string;
  processing_completed_at: string;
  total_processing_time_seconds: number;
  results: FraudAnalysisResponse[];
  errors: string[];
}

export interface BaselineGenerationRequest {
  meter_id: string;
  days_lookback: number;
  force_regenerate: boolean;
}

export interface BaselineResponse {
  meter_id: string;
  baseline_profile: Record<string, any>;
  generated_at: string;
  data_points_used: number;
  days_analyzed: number;
}

export interface FraudDetectionSystemStatus {
  system_initialized: boolean;
  last_training_time: string;
  configuration: Record<string, any>;
  processing_statistics: Record<string, any>;
  component_status: Record<string, any>;
}

export interface FraudDetectionSystemConfig {
  anomaly_detection_enabled: boolean;
  classification_enabled: boolean;
  alert_generation_enabled: boolean;
  min_confidence_threshold: number;
  batch_size: number;
}

export interface FraudDetectionStatistics {
  time_range: string;
  total_analyses: number;
  fraud_cases_detected: number;
  false_positives: number;
  confirmed_fraud: number;
  processing_time_avg: number;
  accuracy_rate: number;
  anomaly_types: Record<string, number>;
  temporal_distribution: Record<string, number>;
  geographical_distribution: Record<string, number>;
  financial_impact: {
    estimated_total_loss: number;
    recovered_amount: number;
    prevention_savings: number;
  };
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

// Monitoring types
export interface SystemHealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  uptime_seconds: number;
  version: string;
  components: ComponentHealth[];
  overall_score: number;
}

export interface ComponentHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  response_time_ms?: number;
  last_check: string;
  details?: Record<string, any>;
}

export interface SystemMetrics {
  timestamp: string;
  cpu_usage_percent: number;
  memory_usage_percent: number;
  disk_usage_percent: number;
  network_in_bytes: number;
  network_out_bytes: number;
  active_connections: number;
  request_count: number;
  error_count: number;
  response_time_avg_ms: number;
  database_connections: number;
  queue_size: number;
}

export interface MonitoringAlert {
  alert_id: string;
  alert_type: 'system' | 'performance' | 'security' | 'infrastructure';
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: 'active' | 'acknowledged' | 'resolved';
  title: string;
  description: string;
  source: string;
  detected_at: string;
  acknowledged_at?: string;
  resolved_at?: string;
  acknowledged_by?: string;
  resolved_by?: string;
  details?: Record<string, any>;
}

export interface AlertHistory {
  alert_id: string;
  alert_type: string;
  severity: string;
  status: string;
  title: string;
  description: string;
  source: string;
  detected_at: string;
  acknowledged_at?: string;
  resolved_at?: string;
  acknowledged_by?: string;
  resolved_by?: string;
  duration_seconds?: number;
}

export interface MonitoringStatus {
  status: 'operational' | 'degraded' | 'maintenance' | 'outage';
  timestamp: string;
  uptime_percentage: number;
  active_alerts_count: number;
  critical_alerts_count: number;
  last_health_check: string;
  services: ServiceStatus[];
}

export interface ServiceStatus {
  name: string;
  status: 'up' | 'down' | 'degraded';
  uptime_percentage: number;
  response_time_ms: number;
  last_check: string;
}

export interface AlertAcknowledgeRequest {
  acknowledged_by: string;
  notes?: string;
}

export interface AlertResolveRequest {
  resolved_by: string;
  resolution: string;
  notes?: string;
}

export interface SmsWebhookPayload {
  alert_id?: string;
  message: string;
  timestamp: string;
  source: string;
  severity?: string;
  details?: Record<string, any>;
}

export interface TestAlertRequest {
  alert_type?: 'system' | 'performance' | 'security' | 'infrastructure';
  severity?: 'low' | 'medium' | 'high' | 'critical';
  title?: string;
  description?: string;
}

// Predictive Maintenance types
export interface SensorData {
  equipment_id: string;
  timestamp: string;
  voltage_l1: number;
  voltage_l2: number;
  voltage_l3: number;
  current_l1: number;
  current_l2: number;
  current_l3: number;
  active_power: number;
  reactive_power: number;
  frequency: number;
  winding_temp_1: number;
  winding_temp_2: number;
  oil_temp_top: number;
  oil_temp_bottom: number;
  ambient_temperature: number;
  vibration_x: number;
  vibration_y: number;
  vibration_z: number;
  bearing_temp_1: number;
  bearing_temp_2: number;
  hydrogen_ppm: number;
  methane_ppm: number;
  ethane_ppm: number;
  ethylene_ppm: number;
  acetylene_ppm: number;
  carbon_monoxide_ppm: number;
  carbon_dioxide_ppm: number;
  insulation_resistance: number;
  power_factor: number;
  measurement_source: string;
}

export interface EquipmentHealth {
  equipment_id: string;
  timestamp: string;
  overall_health_score: number;
  health_status: 'excellent' | 'good' | 'fair' | 'poor' | 'critical';
  component_scores: Record<string, number>;
  anomalies: Anomaly[];
  trend_indicators: Record<string, number>;
  recommendations: string[];
}

export interface EquipmentStatus {
  equipment_id: string;
  timestamp: string;
  operational_status: 'operational' | 'maintenance' | 'fault' | 'offline';
  health_status: 'excellent' | 'good' | 'fair' | 'poor' | 'critical';
  health_score: number;
  component_scores: Record<string, number>;
  active_anomalies: Anomaly[];
  performance_metrics: Record<string, number>;
  last_maintenance: string;
  next_maintenance_due: string;
  uptime_hours: number;
  availability_percent: number;
}

export interface EquipmentStatusHistory {
  equipment_id: string;
  timestamp: string;
  change_type: 'health_degradation' | 'health_improvement' | 'operational_status' | 'maintenance_status' | 'anomaly_detected' | 'anomaly_cleared';
  previous_value: any;
  new_value: any;
  description: string;
}

export interface HealthSummary {
  total_equipment: number;
  health_distribution: Record<string, number>;
  critical_equipment: EquipmentHealth[];
  maintenance_due: MaintenanceRecommendation[];
}

export interface SensorRegistration {
  sensor_id: string;
  equipment_id: string;
  sensor_type: 'temperature' | 'vibration' | 'pressure' | 'current' | 'voltage' | 'gas' | 'acoustic';
  protocol: 'mqtt' | 'http' | 'modbus' | 'opcua';
  endpoint: string;
  polling_interval: number;
  data_mapping: Record<string, string>;
  authentication: Record<string, string>;
  enabled: boolean;
}

export interface SensorStatus {
  sensor_id: string;
  equipment_id: string;
  status: 'online' | 'offline' | 'error' | 'maintenance';
  last_reading: string;
  last_error?: string;
  connection_quality: number;
  data_quality: number;
  uptime_percentage: number;
}

export interface SimulationRequest {
  equipment_id: string;
  duration_minutes: number;
}

export interface Anomaly {
  anomaly_id: string;
  equipment_id: string;
  component: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  confidence: number;
  detected_at: string;
  description: string;
  indicators: Record<string, any>;
  status: 'active' | 'resolved' | 'false_positive';
  resolved_at?: string;
}

export interface DashboardOverview {
  total_equipment: number;
  healthy_equipment: number;
  warning_equipment: number;
  critical_equipment: number;
  active_anomalies: number;
  pending_maintenance: number;
  upcoming_maintenance: MaintenanceRecommendation[];
  recent_anomalies: Anomaly[];
  health_trends: {
    timestamp: string;
    average_health_score: number;
  }[];
}

export interface RULPrediction {
  equipment_id: string;
  prediction_date: string;
  remaining_life_days: number;
  confidence: number;
  failure_mode: string;
  contributing_factors: string[];
  uncertainty_range: [number, number];
}

export interface FailurePrediction {
  equipment_id: string;
  prediction_date: string;
  failure_probability: number;
  predicted_failure_time: string;
  failure_mode: string;
  warning_level: 'low' | 'medium' | 'high' | 'critical';
  confidence: number;
  key_indicators: {
    indicator: string;
    value: number;
    threshold: number;
    contribution: number;
  }[];
}

export interface MaintenanceOptimizationRequest {
  equipment_ids: string[];
  planning_horizon_days: number;
}

export interface MaintenanceRecommendation {
  equipment_id: string;
  maintenance_type: 'preventive' | 'predictive' | 'corrective' | 'condition_based';
  recommended_date: string;
  priority: 'low' | 'medium' | 'high' | 'critical';
  estimated_duration_hours: number;
  estimated_cost: number;
  risk_if_deferred: number;
  required_resources: string[];
  maintenance_tasks: string[];
}

export interface WorkOrder {
  work_order_id: string;
  equipment_id: string;
  equipment_name: string;
  substation_name: string;
  maintenance_type: 'preventive' | 'predictive' | 'corrective' | 'emergency';
  priority: 'emergency' | 'high' | 'medium' | 'low';
  status: 'draft' | 'scheduled' | 'in_progress' | 'completed' | 'cancelled';
  title: string;
  description: string;
  requested_date: string;
  scheduled_start_date?: string;
  scheduled_end_date?: string;
  actual_start_date?: string;
  actual_end_date?: string;
  assigned_supervisor?: string;
  assigned_technicians: string[];
  estimated_total_hours: number;
  estimated_cost: number;
  completion_percentage: number;
  actual_cost?: number;
  created_at: string;
  updated_at: string;
}

export interface WorkOrderCreateRequest {
  equipment_id: string;
  maintenance_type: 'preventive' | 'predictive' | 'corrective' | 'emergency';
  priority: 'emergency' | 'high' | 'medium' | 'low';
  title: string;
  description: string;
  requested_date: string;
  estimated_cost?: number;
  created_by: string;
}

export interface EmergencyWorkOrderRequest {
  equipment_id: string;
  description: string;
  created_by: string;
}

export interface WorkOrderTask {
  task_id: string;
  description: string;
  estimated_duration_hours: number;
  required_skills: string[];
  required_resources: {
    resource_type: string;
    resource_id: string;
    quantity: number;
  }[];
  safety_requirements: string[];
  status: 'not_started' | 'in_progress' | 'completed' | 'blocked';
  assigned_to?: string;
  actual_start_time?: string;
  actual_end_time?: string;
  notes?: string;
  completion_percentage: number;
}

export interface WorkOrderAssignment {
  supervisor: string;
  technicians: string[];
  scheduled_start: string;
  scheduled_end: string;
}

export interface WorkOrderProgressUpdate {
  task_updates: {
    task_id: string;
    status: 'not_started' | 'in_progress' | 'completed' | 'blocked';
    completion_percentage: number;
    actual_start_time?: string;
    actual_end_time?: string;
    notes?: string;
  }[];
  overall_notes?: string;
}

export interface WorkOrderCompletion {
  completion_notes: string;
  parts_used: {
    part_number: string;
    description: string;
    quantity: number;
    unit_cost: number;
    total_cost: number;
  }[];
  actual_cost: number;
  post_maintenance_condition: string;
}

export interface WorkOrderSummary {
  total_work_orders: number;
  status_distribution: Record<string, number>;
  priority_distribution: Record<string, number>;
  overdue_count: number;
  completion_rate: number;
  average_completion_time_hours: number;
}

export interface MaintenanceHistory {
  maintenance_id: string;
  equipment_id: string;
  maintenance_type: 'preventive' | 'predictive' | 'corrective' | 'condition_based';
  work_order_number?: string;
  description: string;
  scheduled_date: string;
  actual_start_date?: string;
  actual_end_date?: string;
  duration_hours?: number;
  technician_name?: string;
  supervisor_name?: string;
  work_performed: string;
  parts_replaced: {
    part_number: string;
    description: string;
    quantity: number;
    cost: number;
  }[];
  total_cost: number;
  post_maintenance_condition: string;
  status: string;
  created_at: string;
}

export interface MaintenancePerformance {
  equipment_id: string;
  period_start: string;
  period_end: string;
  total_maintenance_hours: number;
  planned_maintenance_hours: number;
  unplanned_maintenance_hours: number;
  mtbf_hours: number;
  mttr_hours: number;
  availability_percentage: number;
  total_maintenance_cost: number;
  cost_per_maintenance_hour: number;
  parts_cost_percentage: number;
  labor_cost_percentage: number;
  schedule_compliance_percentage: number;
  first_time_fix_rate: number;
  preventive_maintenance_percentage: number;
  repeat_failure_rate: number;
  maintenance_effectiveness: number;
  condition_improvement_score: number;
}

export interface MaintenanceDashboard {
  work_orders: WorkOrder[];
  performance_metrics: MaintenancePerformance[];
  alerts: Alert[];
  upcoming_maintenance: MaintenanceRecommendation[];
  overdue_maintenance: WorkOrder[];
}

export interface AlgorithmStatus {
  algorithm_name: string;
  version: string;
  status: 'running' | 'stopped' | 'error';
  last_run: string;
  next_run?: string;
  performance_metrics: Record<string, number>;
  configuration: Record<string, any>;
}

export interface ValidationResult {
  test_name: string;
  metric: string;
  value: number;
  threshold: number;
  passed: boolean;
  details: Record<string, any>;
  timestamp: string;
}

export interface ValidationSummary {
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  overall_pass_rate: number;
  results: ValidationResult[];
}

// Predictive Maintenance Validation Types
export interface PMValidationResult {
  test_id: string;
  test_name: string;
  algorithm_type: string;
  equipment_type: string;
  status: 'passed' | 'failed' | 'warning' | 'running';
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1_score?: number;
  details?: {
    dataset_size: number;
    training_time: number;
    model_size: number;
  };
  error_message?: string;
  timestamp: string;
}

export interface AlgorithmPerformance {
  overall_accuracy: number;
  accuracy_confidence_interval: number;
  average_response_time: number;
  response_time_p95: number;
  model_uptime_percentage: number;
  performance_by_algorithm: Record<string, {
    accuracy: number;
    precision: number;
    recall: number;
    f1_score: number;
    test_count: number;
  }>;
  resource_usage: {
    cpu_usage_percentage: number;
    cpu_usage_average: number;
    memory_usage_mb: number;
    memory_usage_peak_mb: number;
    storage_usage_gb: number;
    model_storage_gb: number;
  };
}