/**
 * API Client for EDG-IA Backend Services
 * Provides centralized HTTP client with authentication and error handling
 */

import type { 
  SubmitMeterDataRequest, 
  SubmitMeterDataBatchRequest, 
  SubmitEncryptedMeterDataRequest 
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
  async getAlerts(status?: string, severity?: string) {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (severity) params.append('severity', severity);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/alerts${query}`);
  }

  async getAlert(alertId: string) {
    return this.request(`/alerts/${alertId}`);
  }

  async updateAlertStatus(alertId: string, status: string) {
    return this.request(`/alerts/${alertId}/status`, {
      method: 'PATCH',
      body: { status },
    });
  }

  // Fraud detection endpoints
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
  async getMaintenanceTasks(status?: string) {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/predictive-maintenance${query}`);
  }

  async getEquipmentHealth(equipmentId?: string) {
    const query = equipmentId ? `?equipment_id=${equipmentId}` : '';
    return this.request(`/predictive-maintenance/health${query}`);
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
        this.getMaintenanceTasks()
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