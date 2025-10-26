/**
 * API Client for EDG-IA Backend Services
 * Provides centralized HTTP client with authentication and error handling
 */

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
      return localStorage.getItem('edg_auth_token');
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
  async login(username: string, password: string) {
    return this.request('/auth/login', {
      method: 'POST',
      body: { username, password },
      requireAuth: false,
    });
  }

  async logout() {
    return this.request('/auth/logout', {
      method: 'POST',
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

  // Customer endpoints
  async getCustomers(page: number = 1, limit: number = 50) {
    return this.request(`/customers?page=${page}&limit=${limit}`);
  }

  async getCustomer(customerId: string) {
    return this.request(`/customers/${customerId}`);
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

  // Meter endpoints
  async getMeters(page: number = 1, limit: number = 50) {
    return this.request(`/meters?page=${page}&limit=${limit}`);
  }

  async getMeter(meterId: string) {
    return this.request(`/meters/${meterId}`);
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