/**
 * TypeScript type definitions for EDG-IA Dashboard
 */

// Authentication types
export interface User {
  id: string;
  username: string;
  email: string;
  role: 'admin' | 'operator' | 'viewer';
  permissions: string[];
  lastLogin?: Date;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
}

// Meter types
export interface Meter {
  id: string;
  serialNumber: string;
  customerId: string;
  location: {
    latitude: number;
    longitude: number;
    address: string;
    zone: string;
  };
  status: 'online' | 'offline' | 'maintenance' | 'error';
  lastReading: Date;
  installationDate: Date;
  meterType: string;
  communicationType: 'GPRS' | 'LoRaWAN' | 'Ethernet';
  firmwareVersion: string;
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
  id: string;
  name: string;
  email?: string;
  phone?: string;
  address: string;
  customerType: 'residential' | 'commercial' | 'industrial';
  connectionType: string;
  tariffPlan: string;
  registrationDate: Date;
  status: 'active' | 'inactive' | 'suspended';
  meters: string[];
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