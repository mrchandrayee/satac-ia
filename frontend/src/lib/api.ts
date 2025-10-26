/**
 * API Client for EDG-IA Backend Services
 * Provides centralized HTTP client with authentication and error handling
 */

import type { 
  SubmitMeterDataRequest, 
  SubmitMeterDataBatchRequest, 
  SubmitEncryptedMeterDataRequest,
  FraudAnalysisRequest,
  BatchFraudAnalysisRequest,
  BaselineGenerationRequest,
  FraudDetectionSystemConfig
} from '../types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const API_VERSION = '/api/v1';

interface ApiResponse<T = any> {
  data?: T;
  error?: string;
  message?: string;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  headers?: Record<string, string>;
  body?: any;
  requireAuth?: boolean;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE_URL) {
    this.baseUrl = baseUrl;
  }

  private getAuthToken(): string | null {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('edg_access_token');
    }
    return null;
  }

  private getHeaders(options: RequestOptions = {}): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (options.requireAuth !== false) {
      const token = this.getAuthToken();
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
    }

    return headers;
  }

  private async request<T>(
    endpoint: string, 
    options: RequestOptions = {}
  ): Promise<ApiResponse<T>> {
    const url = `${this.baseUrl}${API_VERSION}${endpoint}`;
    const config: RequestInit = {
      method: options.method || 'GET',
      headers: this.getHeaders(options),
    };

    if (options.body && options.method !== 'GET') {
      config.body = JSON.stringify(options.body);
    }

    try {
      const response = await fetch(url, config);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.message || `HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      return { data };
    } catch (error) {
      console.error(`API request failed: ${options.method || 'GET'} ${url}`, error);
      return { 
        error: error instanceof Error ? error.message : 'Unknown error occurred' 
      };
    }
  }

  // Authentication endpoints
  async login(credentials: { username: string; password: string; mfa_code?: string }) {
    return this.request('/auth/login', {
      method: 'POST',
      body: credentials,
      requireAuth: false,
    });
  }

  async logout() {
    return this.request('/auth/logout', {
      method: 'POST',
    });
  }

  async getCurrentUser() {
    return this.request('/auth/me');
  }

  async setupMFA() {
    return this.request('/auth/setup-mfa', {
      method: 'POST',
    });
  }

  async enableMFA(mfaCode: string) {
    const params = new URLSearchParams({ mfa_code: mfaCode });
    return this.request(`/auth/enable-mfa?${params.toString()}`, {
      method: 'POST',
    });
  }

  async disableMFA(password: string, mfaCode: string) {
    const params = new URLSearchParams({ password, mfa_code: mfaCode });
    return this.request(`/auth/disable-mfa?${params.toString()}`, {
      method: 'POST',
    });
  }

  async getUserSessions() {
    return this.request('/auth/sessions');
  }

  async revokeSession(sessionId: string) {
    return this.request(`/auth/sessions/${sessionId}`, {
      method: 'DELETE',
    });
  }

  async refreshToken(refreshToken: string) {
    const params = new URLSearchParams({ refresh_token: refreshToken });
    return this.request(`/auth/refresh?${params.toString()}`, {
      method: 'POST',
      requireAuth: false,
    });
  }

  async createUser(userData: any) {
    return this.request('/auth/users', {
      method: 'POST',
      body: userData,
    });
  }

  async getUsers(skip: number = 0, limit: number = 100) {
    return this.request(`/auth/users?skip=${skip}&limit=${limit}`);
  }

  async updateUser(userId: string, userData: any) {
    return this.request(`/auth/users/${userId}`, {
      method: 'PUT',
      body: userData,
    });
  }

  // Health check
  async healthCheck() {
    return this.request('/health', { requireAuth: false });
  }

  // Meter data endpoints
  async getMeterData(meterId?: string, startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (meterId) params.append('meter_id', meterId);
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/meter-data${query}`);
  }

  async submitMeterData(data: any) {
    return this.request('/meter-data', {
      method: 'POST',
      body: data,
    });
  }

  // Specific meter-data API endpoints
  async submitMeterDataEncrypted(data: SubmitMeterDataRequest) {
    return this.request('/meter-data/submit', {
      method: 'POST',
      body: data,
    });
  }

  async submitMeterDataBatch(data: SubmitMeterDataBatchRequest) {
    return this.request('/meter-data/submit-batch', {
      method: 'POST',
      body: data,
    });
  }

  async getMeterLatestReadings(meterId: string) {
    return this.request(`/meter-data/meter/${meterId}/latest`);
  }

  async getMeterDataHealth(meterId: string) {
    return this.request(`/meter-data/meter/${meterId}/health`);
  }

  async getSystemStatistics(startDate?: string, endDate?: string) {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/meter-data/statistics${query}`);
  }

  async submitEncryptedMeterData(data: SubmitEncryptedMeterDataRequest) {
    return this.request('/meter-data/submit-encrypted', {
      method: 'POST',
      body: data,
    });
  }

  async getMeterDataSystemHealth() {
    return this.request('/meter-data/health');
  }

  // Customer endpoints
  async getCustomers(params?: {
    page?: number;
    page_size?: number;
    region?: string;
    customer_type?: string;
    is_active?: boolean;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.page_size) queryParams.append('page_size', params.page_size.toString());
    if (params?.region) queryParams.append('region', params.region);
    if (params?.customer_type) queryParams.append('customer_type', params.customer_type);
    if (params?.is_active !== undefined) queryParams.append('is_active', params.is_active.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/customers${query}`);
  }

  async getCustomer(customerId: string) {
    return this.request(`/customers/${customerId}`);
  }

  async getCustomerByAccount(accountNumber: string) {
    return this.request(`/customers/account/${accountNumber}`);
  }

  async createCustomer(customerData: any) {
    return this.request('/customers', {
      method: 'POST',
      body: customerData,
    });
  }

  async updateCustomer(customerId: string, customerData: any) {
    return this.request(`/customers/${customerId}`, {
      method: 'PUT',
      body: customerData,
    });
  }

  async deactivateCustomer(customerId: string) {
    return this.request(`/customers/${customerId}`, {
      method: 'DELETE',
    });
  }

  async searchCustomers(searchData: any) {
    return this.request('/customers/search', {
      method: 'POST',
      body: searchData,
    });
  }

  // Customer meter assignment endpoints
  async assignMeterToCustomer(customerId: string, meterData: any) {
    return this.request(`/customers/${customerId}/meters`, {
      method: 'POST',
      body: meterData,
    });
  }

  async getCustomerMeters(customerId: string) {
    return this.request(`/customers/${customerId}/meters`);
  }

  async removeMeterFromCustomer(customerId: string, meterId: string) {
    return this.request(`/customers/${customerId}/meters/${meterId}`, {
      method: 'DELETE',
    });
  }

  // Customer preferences endpoints
  async getCustomerPreferences(customerId: string) {
    return this.request(`/customers/${customerId}/preferences`);
  }

  async updateCustomerPreferences(customerId: string, preferencesData: any) {
    return this.request(`/customers/${customerId}/preferences`, {
      method: 'PUT',
      body: preferencesData,
    });
  }

  async getDetailedCustomerPreferences(customerId: string) {
    return this.request(`/customers/${customerId}/preferences/detailed`);
  }

  async manageCommunicationOptIn(customerId: string, optInData: any) {
    return this.request(`/customers/${customerId}/preferences/communication-opt`, {
      method: 'POST',
      body: optInData,
    });
  }

  async bulkUpdatePreferences(customerId: string, preferencesData: any) {
    return this.request(`/customers/${customerId}/preferences/bulk`, {
      method: 'PUT',
      body: preferencesData,
    });
  }

  async getCommunicationStatus(customerId: string) {
    return this.request(`/customers/${customerId}/preferences/communication-status`);
  }

  // Customer consumption endpoints
  async getCustomerConsumptionSummary(customerId: string) {
    return this.request(`/customers/${customerId}/consumption-summary`);
  }

  // Meter endpoints
  async getMeters(params?: {
    page?: number;
    page_size?: number;
    zone?: string;
    status?: string;
    manufacturer?: string;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.page_size) queryParams.append('page_size', params.page_size.toString());
    if (params?.zone) queryParams.append('zone', params.zone);
    if (params?.status) queryParams.append('status', params.status);
    if (params?.manufacturer) queryParams.append('manufacturer', params.manufacturer);

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/meters${query}`);
  }

  async getMeter(meterId: string) {
    return this.request(`/meters/${meterId}`);
  }

  async getMeterBySerial(serialNumber: string) {
    return this.request(`/meters/serial/${serialNumber}`);
  }

  async registerMeter(meterData: any) {
    return this.request('/meters', {
      method: 'POST',
      body: meterData,
    });
  }

  async updateMeter(meterId: string, meterData: any) {
    return this.request(`/meters/${meterId}`, {
      method: 'PUT',
      body: meterData,
    });
  }

  async configureMeter(meterId: string, configData: any) {
    return this.request(`/meters/${meterId}/configure`, {
      method: 'POST',
      body: configData,
    });
  }

  async searchMeters(searchData: any) {
    return this.request('/meters/search', {
      method: 'POST',
      body: searchData,
    });
  }

  async getMeterStatus(meterId: string) {
    return this.request(`/meters/${meterId}/status`);
  }

  async getMeterHealth(meterId: string) {
    return this.request(`/meters/${meterId}/health`);
  }

  async getMeterMaintenance(meterId: string) {
    return this.request(`/meters/${meterId}/maintenance`);
  }

  // Alert endpoints
  async getAlerts(params?: {
    page?: number;
    page_size?: number;
    status?: string;
    severity?: string;
    alert_type?: string;
    assigned_to?: string;
    start_date?: string;
    end_date?: string;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.page_size) queryParams.append('page_size', params.page_size.toString());
    if (params?.status) queryParams.append('status', params.status);
    if (params?.severity) queryParams.append('severity', params.severity);
    if (params?.alert_type) queryParams.append('alert_type', params.alert_type);
    if (params?.assigned_to) queryParams.append('assigned_to', params.assigned_to);
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/alerts${query}`);
  }

  async getAlert(alertId: string) {
    return this.request(`/alerts/${alertId}`);
  }

  async createAlert(alertData: any) {
    return this.request('/alerts/', {
      method: 'POST',
      body: alertData,
    });
  }

  async updateAlert(alertId: string, alertData: any) {
    return this.request(`/alerts/${alertId}`, {
      method: 'PUT',
      body: alertData,
    });
  }

  async searchAlerts(searchData: any) {
    return this.request('/alerts/search', {
      method: 'POST',
      body: searchData,
    });
  }

  async assignAlert(alertId: string, assignData: any) {
    return this.request(`/alerts/${alertId}/assign`, {
      method: 'POST',
      body: assignData,
    });
  }

  async startInvestigation(alertId: string, investigationData: any) {
    return this.request(`/alerts/${alertId}/investigate`, {
      method: 'POST',
      body: investigationData,
    });
  }

  async resolveAlert(alertId: string, resolutionData: any) {
    return this.request(`/alerts/${alertId}/resolve`, {
      method: 'POST',
      body: resolutionData,
    });
  }

  async addAlertEvidence(alertId: string, evidenceData: any) {
    return this.request(`/alerts/${alertId}/evidence`, {
      method: 'POST',
      body: evidenceData,
    });
  }

  async getAlertEvidence(alertId: string) {
    return this.request(`/alerts/${alertId}/evidence`);
  }

  async getAlertDashboardSummary(timeRange: string = '24h') {
    return this.request(`/alerts/dashboard/summary?time_range=${timeRange}`);
  }

  async getPendingEscalations() {
    return this.request('/alerts/escalations/pending');
  }

  // Fraud detection endpoints
  async analyzeFraud(data: FraudAnalysisRequest) {
    return this.request('/fraud-detection/analyze', {
      method: 'POST',
      body: data,
    });
  }

  async batchAnalyzeFraud(data: BatchFraudAnalysisRequest) {
    return this.request('/fraud-detection/batch-analyze', {
      method: 'POST',
      body: data,
    });
  }

  async generateBaseline(data: BaselineGenerationRequest) {
    return this.request('/fraud-detection/baseline/generate', {
      method: 'POST',
      body: data,
    });
  }

  async getBaseline(meterId: string) {
    return this.request(`/fraud-detection/baseline/${meterId}`);
  }

  async getFraudDetectionSystemStatus() {
    return this.request('/fraud-detection/system/status');
  }

  async configureFraudDetectionSystem(config: FraudDetectionSystemConfig) {
    return this.request('/fraud-detection/system/configure', {
      method: 'POST',
      body: config,
    });
  }

  async retrainFraudDetectionModels() {
    return this.request('/fraud-detection/system/retrain', {
      method: 'POST',
    });
  }

  async getFraudDetectionStatistics(timeRange: string = '7d') {
    return this.request(`/fraud-detection/statistics?time_range=${timeRange}`);
  }

  // Legacy fraud endpoints (keeping for backward compatibility)
  async getFraudCases(status?: string) {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/fraud${query}`);
  }

  async getFraudCase(caseId: string) {
    return this.request(`/fraud/${caseId}`);
  }

  // Predictive maintenance endpoints
  // Sensor data submission
  async submitSensorData(sensorData: any) {
    return this.request('/predictive-maintenance/sensor-data', {
      method: 'POST',
      body: sensorData,
    });
  }

  // Equipment health endpoints
  async getEquipmentHealth(equipmentId: string) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/health`);
  }

  async getEquipmentStatus(equipmentId: string) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/status`);
  }

  async getEquipmentStatusHistory(equipmentId: string, params?: {
    start_time?: string;
    end_time?: string;
    change_types?: string[];
    limit?: number;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.start_time) queryParams.append('start_time', params.start_time);
    if (params?.end_time) queryParams.append('end_time', params.end_time);
    if (params?.change_types) {
      params.change_types.forEach(type => queryParams.append('change_types', type));
    }
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/status-history${query}`);
  }

  // Health summary
  async getHealthSummary(params?: {
    substation_name?: string;
    equipment_type?: string;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.substation_name) queryParams.append('substation_name', params.substation_name);
    if (params?.equipment_type) queryParams.append('equipment_type', params.equipment_type);

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/health-summary${query}`);
  }

  // Sensor management
  async registerSensor(sensorData: any) {
    return this.request('/predictive-maintenance/sensors/register', {
      method: 'POST',
      body: sensorData,
    });
  }

  async unregisterSensor(sensorId: string) {
    return this.request(`/predictive-maintenance/sensors/${sensorId}`, {
      method: 'DELETE',
    });
  }

  async getSensorsStatus() {
    return this.request('/predictive-maintenance/sensors/status');
  }

  async testSensorConnection(sensorId: string) {
    return this.request(`/predictive-maintenance/sensors/${sensorId}/test`, {
      method: 'POST',
    });
  }

  // Equipment simulation
  async simulateEquipmentData(equipmentId: string, durationMinutes: number = 60) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/simulate?duration_minutes=${durationMinutes}`, {
      method: 'POST',
    });
  }

  // Anomalies
  async getEquipmentAnomalies(equipmentId: string, params?: {
    start_time?: string;
    end_time?: string;
    severity_threshold?: number;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.start_time) queryParams.append('start_time', params.start_time);
    if (params?.end_time) queryParams.append('end_time', params.end_time);
    if (params?.severity_threshold) queryParams.append('severity_threshold', params.severity_threshold.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/anomalies${query}`);
  }

  // Dashboard overview
  async getDashboardOverview() {
    return this.request('/predictive-maintenance/dashboard/overview');
  }

  // Predictions
  async getRULPrediction(equipmentId: string) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/rul-prediction`);
  }

  async getFailurePrediction(equipmentId: string, predictionHorizonHours: number = 168) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/failure-prediction?prediction_horizon_hours=${predictionHorizonHours}`);
  }

  // Maintenance scheduling
  async optimizeMaintenanceSchedule(request: any) {
    return this.request('/predictive-maintenance/maintenance-schedule/optimize', {
      method: 'POST',
      body: request,
    });
  }

  async getEquipmentMaintenanceRecommendations(equipmentId: string, planningHorizonDays: number = 90) {
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/maintenance-recommendations?planning_horizon_days=${planningHorizonDays}`);
  }

  // Algorithms
  async getAlgorithmsStatus() {
    return this.request('/predictive-maintenance/algorithms/status');
  }

  // Work orders
  async createWorkOrder(workOrderData: any) {
    return this.request('/predictive-maintenance/work-orders', {
      method: 'POST',
      body: workOrderData,
    });
  }

  async getWorkOrders(params?: {
    equipment_id?: string;
    status?: string;
    priority?: string;
    limit?: number;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.equipment_id) queryParams.append('equipment_id', params.equipment_id);
    if (params?.status) queryParams.append('status', params.status);
    if (params?.priority) queryParams.append('priority', params.priority);
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/work-orders${query}`);
  }

  async createEmergencyWorkOrder(equipmentId: string, description: string, createdBy: string) {
    return this.request(`/predictive-maintenance/work-orders/emergency?equipment_id=${equipmentId}&description=${encodeURIComponent(description)}&created_by=${createdBy}`, {
      method: 'POST',
    });
  }

  async getWorkOrder(workOrderId: string) {
    return this.request(`/predictive-maintenance/work-orders/${workOrderId}`);
  }

  async getWorkOrderTasks(workOrderId: string) {
    return this.request(`/predictive-maintenance/work-orders/${workOrderId}/tasks`);
  }

  async assignWorkOrder(workOrderId: string, assignmentData: any) {
    return this.request(`/predictive-maintenance/work-orders/${workOrderId}/assign`, {
      method: 'PUT',
      body: assignmentData,
    });
  }

  async updateWorkOrderProgress(workOrderId: string, progressData: any) {
    return this.request(`/predictive-maintenance/work-orders/${workOrderId}/progress`, {
      method: 'PUT',
      body: progressData,
    });
  }

  async completeWorkOrder(workOrderId: string, completionData: any) {
    return this.request(`/predictive-maintenance/work-orders/${workOrderId}/complete`, {
      method: 'PUT',
      body: completionData,
    });
  }

  async prioritizeWorkOrders(workOrderIds: string[]) {
    return this.request('/predictive-maintenance/work-orders/prioritize', {
      method: 'POST',
      body: workOrderIds,
    });
  }

  // Maintenance performance
  async getMaintenancePerformance(equipmentId: string, params?: {
    start_date?: string;
    end_date?: string;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/maintenance-performance${query}`);
  }

  // Work orders summary
  async getWorkOrdersSummary() {
    return this.request('/predictive-maintenance/work-orders/summary');
  }

  // Maintenance history
  async getEquipmentMaintenanceHistory(equipmentId: string, params?: {
    start_date?: string;
    end_date?: string;
    maintenance_type?: string;
    limit?: number;
  }) {
    const queryParams = new URLSearchParams();
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);
    if (params?.maintenance_type) queryParams.append('maintenance_type', params.maintenance_type);
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request(`/predictive-maintenance/equipment/${equipmentId}/maintenance-history${query}`);
  }

  // Maintenance dashboard
  async getMaintenanceDashboard() {
    return this.request('/predictive-maintenance/maintenance-dashboard');
  }

  // Validation endpoints
  async validateRULPredictions(validationPeriodDays: number = 365, equipmentIds?: string[]) {
    const queryParams = new URLSearchParams();
    queryParams.append('validation_period_days', validationPeriodDays.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request('/predictive-maintenance/validation/rul-predictions', {
      method: 'POST',
      body: equipmentIds || [],
    });
  }

  async validateFailurePredictions(validationPeriodDays: number = 365, predictionHorizonHours: number = 72, equipmentIds?: string[]) {
    const queryParams = new URLSearchParams();
    queryParams.append('validation_period_days', validationPeriodDays.toString());
    queryParams.append('prediction_horizon_hours', predictionHorizonHours.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request('/predictive-maintenance/validation/failure-predictions', {
      method: 'POST',
      body: equipmentIds || [],
    });
  }

  async validateMaintenanceScheduling(validationPeriodDays: number = 180, equipmentIds?: string[]) {
    const queryParams = new URLSearchParams();
    queryParams.append('validation_period_days', validationPeriodDays.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request('/predictive-maintenance/validation/maintenance-scheduling', {
      method: 'POST',
      body: equipmentIds || [],
    });
  }

  async validateHealthMonitoring(validationPeriodDays: number = 90, equipmentIds?: string[]) {
    const queryParams = new URLSearchParams();
    queryParams.append('validation_period_days', validationPeriodDays.toString());

    const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
    return this.request('/predictive-maintenance/validation/health-monitoring', {
      method: 'POST',
      body: equipmentIds || [],
    });
  }

  async runAllValidations(equipmentIds?: string[]) {
    return this.request('/predictive-maintenance/validation/run-all', {
      method: 'POST',
      body: equipmentIds || [],
    });
  }

  async getValidationSummary() {
    return this.request('/predictive-maintenance/validation/summary');
  }

  // Validation dashboard methods
  async getValidationResults() {
    return this.request('/predictive-maintenance/validation/results');
  }

  async getAlgorithmPerformance() {
    return this.request('/predictive-maintenance/validation/algorithm-performance');
  }

  async runValidationTest(testConfig?: any) {
    return this.request('/predictive-maintenance/validation/run-test', {
      method: 'POST',
      body: testConfig || {},
    });
  }

  async updateAlgorithmConfig(config: any) {
    return this.request('/predictive-maintenance/validation/algorithm-config', {
      method: 'PUT',
      body: config,
    });
  }

  // Analytics endpoints
  async getNetworkAnalytics(timeRange: string = '24h') {
    return this.request(`/analytics/network-analytics?time_range=${timeRange}`);
  }

  async getConsumptionAnalytics(timeRange: string = '24h') {
    return this.request(`/analytics/consumption-analytics?time_range=${timeRange}`);
  }

  async getCustomerSegmentation() {
    return this.request('/analytics/customer-segmentation');
  }

  async getLoadForecast(forecastHorizon: number = 24, zoneId?: string) {
    const params = new URLSearchParams();
    params.append('forecast_horizon', forecastHorizon.toString());
    if (zoneId) params.append('zone_id', zoneId);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/analytics/load-forecast${query}`);
  }

  async getConsumptionTrends(days: number = 30) {
    return this.request(`/analytics/consumption-trends?days=${days}`);
  }

  async getCustomerProfile(customerId: string) {
    return this.request(`/analytics/customer-profile/${customerId}`);
  }

  async getKPIReport(reportDate?: string) {
    const params = reportDate ? `?report_date=${reportDate}` : '';
    return this.request(`/analytics/kpi-report${params}`);
  }

  async getInteractiveDashboard(timeRange: string = '24h') {
    return this.request(`/analytics/dashboard?time_range=${timeRange}`);
  }

  // Monitoring endpoints
  async getSystemHealth() {
    return this.request('/monitoring/health');
  }

  async getComponentHealth(component: string) {
    return this.request(`/monitoring/health/${component}`);
  }

  async triggerHealthCheck() {
    return this.request('/monitoring/health/check', {
      method: 'POST',
    });
  }

  async getSystemMetrics() {
    return this.request('/monitoring/metrics/system');
  }

  async getMonitoringAlerts(severity?: string) {
    const params = new URLSearchParams();
    if (severity) params.append('severity', severity);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/monitoring/alerts${query}`);
  }

  async getAlertHistory(limit: number = 100) {
    return this.request(`/monitoring/alerts/history?limit=${limit}`);
  }

  async acknowledgeMonitoringAlert(alertId: string, acknowledgeData: any) {
    return this.request(`/monitoring/alerts/${alertId}/acknowledge`, {
      method: 'POST',
      body: acknowledgeData,
    });
  }

  async resolveMonitoringAlert(alertId: string, resolveData: any) {
    return this.request(`/monitoring/alerts/${alertId}/resolve`, {
      method: 'POST',
      body: resolveData,
    });
  }

  async handleSmsWebhook(webhookData: any) {
    return this.request('/monitoring/alerts/webhook/sms', {
      method: 'POST',
      body: webhookData,
    });
  }

  async createTestAlert(testData?: any) {
    return this.request('/monitoring/alerts/test', {
      method: 'POST',
      body: testData || {},
    });
  }

  async getMonitoringStatus() {
    return this.request('/monitoring/status');
  }

  // Dashboard data aggregation
  async getDashboardData() {
    try {
      const [
        networkStatus,
        consumption,
        alerts,
        fraud,
        maintenance
      ] = await Promise.all([
        this.getNetworkAnalytics(),
        this.getConsumptionAnalytics(),
        this.getAlerts(),
        this.getFraudCases(),
        this.getWorkOrders({ limit: 10 })
      ]);

      return {
        data: {
          networkStatus: networkStatus.data,
          consumption: consumption.data,
          alerts: alerts.data,
          fraud: fraud.data,
          maintenance: maintenance.data,
        }
      };
    } catch (error) {
      return {
        error: 'Failed to load dashboard data'
      };
    }
  }
}

// Export singleton instance
export const apiClient = new ApiClient();

// Export types for use in components
export type { ApiResponse };