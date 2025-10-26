"use client";

import { useState, useEffect } from "react";
import { apiClient } from "@/lib/api";
import type {
  Meter,
  MeterListResponse,
  MeterCreateRequest,
  MeterUpdateRequest,
  MeterConfigurationRequest,
  MeterSearchRequest,
  MeterStatus,
  MeterHealth,
  MeterMaintenance
} from "@/types";

export default function MetersPage() {
  const [activeTab, setActiveTab] = useState<'list' | 'create' | 'search' | 'status' | 'health' | 'maintenance'>('list');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // List meters state
  const [meters, setMeters] = useState<Meter[]>([]);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 50,
    total_count: 0,
    total_pages: 0
  });
  const [filters, setFilters] = useState({
    zone: '',
    status: '',
    manufacturer: ''
  });

  // Create meter state
  const [createForm, setCreateForm] = useState<MeterCreateRequest>({
    meter_id: '',
    serial_number: '',
    manufacturer: '',
    model: '',
    firmware_version: '',
    latitude: 0,
    longitude: 0,
    address: '',
    zone: '',
    max_current: 100,
    voltage_rating: 230,
    accuracy_class: '0.2',
    communication_type: 'GPRS',
    sim_card_number: '',
    network_address: '',
    sampling_rate_seconds: 60
  });

  // Update meter state
  const [selectedMeter, setSelectedMeter] = useState<Meter | null>(null);
  const [updateForm, setUpdateForm] = useState<MeterUpdateRequest>({});

  // Configuration state
  const [configForm, setConfigForm] = useState<MeterConfigurationRequest>({
    sampling_rate_seconds: 60,
    communication_protocol: '',
    network_address: '',
    voltage_threshold_high: 250,
    voltage_threshold_low: 200,
    current_threshold_high: 100,
    tamper_sensitivity: 1,
    transmission_interval_minutes: 15,
    batch_size: 10
  });

  // Search state
  const [searchForm, setSearchForm] = useState<MeterSearchRequest>({
    search_term: '',
    zone: '',
    status: '',
    manufacturer: '',
    communication_type: '',
    limit: 50
  });
  const [searchResults, setSearchResults] = useState<Meter[]>([]);

  // Status/Health/Maintenance state
  const [meterId, setMeterId] = useState('');
  const [meterStatus, setMeterStatus] = useState<MeterStatus | null>(null);
  const [meterHealth, setMeterHealth] = useState<MeterHealth | null>(null);
  const [meterMaintenance, setMeterMaintenance] = useState<MeterMaintenance | null>(null);

  // Load meters list
  const loadMeters = async () => {
    setLoading(true);
    setError(null);

    try {
      const params = {
        page: pagination.page,
        page_size: pagination.page_size,
        ...Object.fromEntries(Object.entries(filters).filter(([_, v]) => v !== ''))
      };

      const result = await apiClient.getMeters(params);
      if (result.error) {
        setError(result.error);
      } else {
        const data = result.data as MeterListResponse;
        setMeters(data.meters);
        setPagination({
          page: data.page,
          page_size: data.page_size,
          total_count: data.total_count,
          total_pages: data.total_pages
        });
      }
    } catch (err) {
      setError('Failed to load meters');
    } finally {
      setLoading(false);
    }
  };

  // Create meter
  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const result = await apiClient.registerMeter(createForm);
      if (result.error) {
        setError(result.error);
      } else {
        setSuccess('Meter created successfully');
        setCreateForm({
          meter_id: '',
          serial_number: '',
          manufacturer: '',
          model: '',
          firmware_version: '',
          latitude: 0,
          longitude: 0,
          address: '',
          zone: '',
          max_current: 100,
          voltage_rating: 230,
          accuracy_class: '0.2',
          communication_type: 'GPRS',
          sim_card_number: '',
          network_address: '',
          sampling_rate_seconds: 60
        });
        if (activeTab === 'list') loadMeters();
      }
    } catch (err) {
      setError('Failed to create meter');
    } finally {
      setLoading(false);
    }
  };

  // Update meter
  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedMeter) return;

    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const result = await apiClient.updateMeter(selectedMeter.meter_id, updateForm);
      if (result.error) {
        setError(result.error);
      } else {
        setSuccess('Meter updated successfully');
        setSelectedMeter(null);
        setUpdateForm({});
        if (activeTab === 'list') loadMeters();
      }
    } catch (err) {
      setError('Failed to update meter');
    } finally {
      setLoading(false);
    }
  };

  // Configure meter
  const handleConfigure = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedMeter) return;

    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const result = await apiClient.configureMeter(selectedMeter.meter_id, configForm);
      if (result.error) {
        setError(result.error);
      } else {
        setSuccess('Meter configured successfully');
      }
    } catch (err) {
      setError('Failed to configure meter');
    } finally {
      setLoading(false);
    }
  };

  // Search meters
  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const result = await apiClient.searchMeters(searchForm);
      if (result.error) {
        setError(result.error);
      } else {
        setSearchResults(result.data as Meter[]);
      }
    } catch (err) {
      setError('Failed to search meters');
    } finally {
      setLoading(false);
    }
  };

  // Get meter status
  const handleGetStatus = async () => {
    if (!meterId) return;
    setLoading(true);
    setError(null);

    try {
      const result = await apiClient.getMeterStatus(meterId);
      if (result.error) {
        setError(result.error);
      } else {
        setMeterStatus(result.data as MeterStatus);
      }
    } catch (err) {
      setError('Failed to get meter status');
    } finally {
      setLoading(false);
    }
  };

  // Get meter health
  const handleGetHealth = async () => {
    if (!meterId) return;
    setLoading(true);
    setError(null);

    try {
      const result = await apiClient.getMeterHealth(meterId);
      if (result.error) {
        setError(result.error);
      } else {
        setMeterHealth(result.data as MeterHealth);
      }
    } catch (err) {
      setError('Failed to get meter health');
    } finally {
      setLoading(false);
    }
  };

  // Get meter maintenance
  const handleGetMaintenance = async () => {
    if (!meterId) return;
    setLoading(true);
    setError(null);

    try {
      const result = await apiClient.getMeterMaintenance(meterId);
      if (result.error) {
        setError(result.error);
      } else {
        setMeterMaintenance(result.data as MeterMaintenance);
      }
    } catch (err) {
      setError('Failed to get meter maintenance info');
    } finally {
      setLoading(false);
    }
  };

  // Load meters on mount and when filters change
  useEffect(() => {
    if (activeTab === 'list') {
      loadMeters();
    }
  }, [activeTab, pagination.page, filters]);

  const tabs = [
    { id: 'list', name: 'List Meters', description: 'View and manage meters' },
    { id: 'create', name: 'Register Meter', description: 'Add new meter to system' },
    { id: 'search', name: 'Search Meters', description: 'Find meters by criteria' },
    { id: 'status', name: 'Meter Status', description: 'Check meter operational status' },
    { id: 'health', name: 'Meter Health', description: 'View health assessments' },
    { id: 'maintenance', name: 'Maintenance', description: 'Maintenance scheduling and history' }
  ];

  return (
    <div className="space-y-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Meter Management</h1>
        <p className="text-gray-600">Comprehensive meter lifecycle management and monitoring</p>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              {tab.name}
            </button>
          ))}
        </nav>
      </div>

      {/* Error/Success Messages */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-md p-4">
          <div className="flex">
            <div className="ml-3">
              <h3 className="text-sm font-medium text-red-800">Error</h3>
              <div className="mt-2 text-sm text-red-700">{error}</div>
            </div>
          </div>
        </div>
      )}

      {success && (
        <div className="bg-green-50 border border-green-200 rounded-md p-4">
          <div className="flex">
            <div className="ml-3">
              <h3 className="text-sm font-medium text-green-800">Success</h3>
              <div className="mt-2 text-sm text-green-700">{success}</div>
            </div>
          </div>
        </div>
      )}

      {/* List Meters */}
      {activeTab === 'list' && (
        <div className="space-y-4">
          {/* Filters */}
          <div className="bg-white p-4 rounded-lg shadow">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Filters</h3>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <input
                type="text"
                placeholder="Zone"
                value={filters.zone}
                onChange={(e) => setFilters(prev => ({ ...prev, zone: e.target.value }))}
                className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
              />
              <input
                type="text"
                placeholder="Status"
                value={filters.status}
                onChange={(e) => setFilters(prev => ({ ...prev, status: e.target.value }))}
                className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
              />
              <input
                type="text"
                placeholder="Manufacturer"
                value={filters.manufacturer}
                onChange={(e) => setFilters(prev => ({ ...prev, manufacturer: e.target.value }))}
                className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
              />
              <button
                onClick={() => setFilters({ zone: '', status: '', manufacturer: '' })}
                className="bg-gray-500 text-white px-4 py-2 rounded-md hover:bg-gray-600"
              >
                Clear Filters
              </button>
            </div>
          </div>

          {/* Meters Table */}
          <div className="bg-white shadow overflow-hidden sm:rounded-md">
            <div className="px-4 py-5 sm:p-6">
              <h3 className="text-lg font-medium text-gray-900 mb-4">
                Meters ({pagination.total_count})
              </h3>

              {loading ? (
                <div className="text-center py-4">Loading...</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Meter ID
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Serial Number
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Manufacturer
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Status
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Zone
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Actions
                        </th>
                      </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                      {meters.map((meter) => (
                        <tr key={meter.meter_id}>
                          <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                            {meter.meter_id}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.serial_number}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.manufacturer}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                              meter.status === 'online' ? 'bg-green-100 text-green-800' :
                              meter.status === 'offline' ? 'bg-red-100 text-red-800' :
                              meter.status === 'maintenance' ? 'bg-yellow-100 text-yellow-800' :
                              'bg-gray-100 text-gray-800'
                            }`}>
                              {meter.status}
                            </span>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.zone}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            <button
                              onClick={() => setSelectedMeter(meter)}
                              className="text-blue-600 hover:text-blue-900 mr-2"
                            >
                              Edit
                            </button>
                            <button
                              onClick={() => setMeterId(meter.meter_id)}
                              className="text-green-600 hover:text-green-900"
                            >
                              Details
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Pagination */}
              <div className="mt-4 flex justify-between items-center">
                <div className="text-sm text-gray-700">
                  Page {pagination.page} of {pagination.total_pages}
                </div>
                <div className="flex space-x-2">
                  <button
                    onClick={() => setPagination(prev => ({ ...prev, page: prev.page - 1 }))}
                    disabled={pagination.page <= 1}
                    className="px-3 py-1 border border-gray-300 rounded-md text-sm disabled:opacity-50"
                  >
                    Previous
                  </button>
                  <button
                    onClick={() => setPagination(prev => ({ ...prev, page: prev.page + 1 }))}
                    disabled={pagination.page >= pagination.total_pages}
                    className="px-3 py-1 border border-gray-300 rounded-md text-sm disabled:opacity-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Create Meter */}
      {activeTab === 'create' && (
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Register New Meter</h3>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">Meter ID</label>
                <input
                  type="text"
                  value={createForm.meter_id}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, meter_id: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Serial Number</label>
                <input
                  type="text"
                  value={createForm.serial_number}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, serial_number: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Manufacturer</label>
                <input
                  type="text"
                  value={createForm.manufacturer}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, manufacturer: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Model</label>
                <input
                  type="text"
                  value={createForm.model}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, model: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Firmware Version</label>
                <input
                  type="text"
                  value={createForm.firmware_version}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, firmware_version: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Communication Type</label>
                <select
                  value={createForm.communication_type}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, communication_type: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="GPRS">GPRS</option>
                  <option value="LoRaWAN">LoRaWAN</option>
                  <option value="Ethernet">Ethernet</option>
                  <option value="WiFi">WiFi</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Latitude</label>
                <input
                  type="number"
                  step="any"
                  value={createForm.latitude}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, latitude: parseFloat(e.target.value) }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Longitude</label>
                <input
                  type="number"
                  step="any"
                  value={createForm.longitude}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, longitude: parseFloat(e.target.value) }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-sm font-medium text-gray-700">Address</label>
                <input
                  type="text"
                  value={createForm.address}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, address: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Zone</label>
                <input
                  type="text"
                  value={createForm.zone}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, zone: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Max Current (A)</label>
                <input
                  type="number"
                  value={createForm.max_current}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, max_current: parseFloat(e.target.value) }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Voltage Rating (V)</label>
                <input
                  type="number"
                  value={createForm.voltage_rating}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, voltage_rating: parseFloat(e.target.value) }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Accuracy Class</label>
                <input
                  type="text"
                  value={createForm.accuracy_class}
                  onChange={(e) => setCreateForm(prev => ({ ...prev, accuracy_class: e.target.value }))}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  required
                />
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={loading}
                className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
              >
                {loading ? 'Creating...' : 'Register Meter'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Search Meters */}
      {activeTab === 'search' && (
        <div className="space-y-4">
          <div className="bg-white p-6 rounded-lg shadow">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Search Meters</h3>
            <form onSubmit={handleSearch} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700">Search Term</label>
                  <input
                    type="text"
                    placeholder="Meter ID, serial number, or address"
                    value={searchForm.search_term}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, search_term: e.target.value }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Zone</label>
                  <input
                    type="text"
                    value={searchForm.zone}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, zone: e.target.value }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Status</label>
                  <input
                    type="text"
                    value={searchForm.status}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, status: e.target.value }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Manufacturer</label>
                  <input
                    type="text"
                    value={searchForm.manufacturer}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, manufacturer: e.target.value }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Communication Type</label>
                  <select
                    value={searchForm.communication_type}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, communication_type: e.target.value }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                  >
                    <option value="">All</option>
                    <option value="GPRS">GPRS</option>
                    <option value="LoRaWAN">LoRaWAN</option>
                    <option value="Ethernet">Ethernet</option>
                    <option value="WiFi">WiFi</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700">Limit</label>
                  <input
                    type="number"
                    value={searchForm.limit}
                    onChange={(e) => setSearchForm(prev => ({ ...prev, limit: parseInt(e.target.value) }))}
                    className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    min="1"
                    max="100"
                  />
                </div>
              </div>
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={loading}
                  className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
                >
                  {loading ? 'Searching...' : 'Search'}
                </button>
              </div>
            </form>
          </div>

          {/* Search Results */}
          {searchResults.length > 0 && (
            <div className="bg-white shadow overflow-hidden sm:rounded-md">
              <div className="px-4 py-5 sm:p-6">
                <h3 className="text-lg font-medium text-gray-900 mb-4">
                  Search Results ({searchResults.length})
                </h3>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Meter ID
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Serial Number
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Manufacturer
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Status
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                          Zone
                        </th>
                      </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                      {searchResults.map((meter) => (
                        <tr key={meter.meter_id}>
                          <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                            {meter.meter_id}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.serial_number}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.manufacturer}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                              meter.status === 'online' ? 'bg-green-100 text-green-800' :
                              meter.status === 'offline' ? 'bg-red-100 text-red-800' :
                              meter.status === 'maintenance' ? 'bg-yellow-100 text-yellow-800' :
                              'bg-gray-100 text-gray-800'
                            }`}>
                              {meter.status}
                            </span>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                            {meter.zone}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Meter Status */}
      {activeTab === 'status' && (
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Meter Status</h3>
          <div className="flex gap-4 mb-4">
            <input
              type="text"
              placeholder="Enter Meter ID"
              value={meterId}
              onChange={(e) => setMeterId(e.target.value)}
              className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
            />
            <button
              onClick={handleGetStatus}
              disabled={loading || !meterId}
              className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? 'Loading...' : 'Get Status'}
            </button>
          </div>

          {meterStatus && (
            <div className="bg-gray-50 p-4 rounded-md">
              <h4 className="font-medium mb-2">Status for Meter {meterStatus.meter_id}</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <p><strong>Tamper Detected:</strong> {meterStatus.tamper_detected ? 'Yes' : 'No'}</p>
                  {meterStatus.tamper_type && <p><strong>Tamper Type:</strong> {meterStatus.tamper_type}</p>}
                  <p><strong>Signal Strength:</strong> {meterStatus.signal_strength}</p>
                  <p><strong>Communication Errors:</strong> {meterStatus.communication_errors}</p>
                  <p><strong>Last Successful Communication:</strong> {new Date(meterStatus.last_successful_communication).toLocaleString()}</p>
                </div>
                <div>
                  <p><strong>Battery Level:</strong> {meterStatus.battery_level}%</p>
                  <p><strong>Internal Temperature:</strong> {meterStatus.internal_temperature}°C</p>
                  <p><strong>Memory Usage:</strong> {meterStatus.memory_usage}%</p>
                  {meterStatus.error_codes.length > 0 && (
                    <div>
                      <strong>Error Codes:</strong>
                      <ul className="list-disc list-inside mt-1">
                        {meterStatus.error_codes.map((code, index) => (
                          <li key={index}>{code}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Meter Health */}
      {activeTab === 'health' && (
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Meter Health Assessment</h3>
          <div className="flex gap-4 mb-4">
            <input
              type="text"
              placeholder="Enter Meter ID"
              value={meterId}
              onChange={(e) => setMeterId(e.target.value)}
              className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
            />
            <button
              onClick={handleGetHealth}
              disabled={loading || !meterId}
              className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? 'Loading...' : 'Get Health'}
            </button>
          </div>

          {meterHealth && (
            <div className="bg-gray-50 p-4 rounded-md">
              <h4 className="font-medium mb-2">Health Assessment for Meter {meterHealth.meter_id}</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <p><strong>Health Score:</strong> {meterHealth.health_score}/100</p>
                  <p><strong>Health Status:</strong>
                    <span className={`ml-2 px-2 py-1 text-xs font-semibold rounded-full ${
                      meterHealth.health_status === 'healthy' ? 'bg-green-100 text-green-800' :
                      meterHealth.health_status === 'warning' ? 'bg-yellow-100 text-yellow-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {meterHealth.health_status}
                    </span>
                  </p>
                  <p><strong>Communication Health:</strong> {meterHealth.communication_health}/100</p>
                  <p><strong>Data Quality Health:</strong> {meterHealth.data_quality_health}/100</p>
                  <p><strong>Hardware Health:</strong> {meterHealth.hardware_health}/100</p>
                </div>
                <div>
                  <p><strong>Last Assessment:</strong> {new Date(meterHealth.last_assessment).toLocaleString()}</p>
                  {meterHealth.recent_issues.length > 0 && (
                    <div>
                      <strong>Recent Issues:</strong>
                      <ul className="list-disc list-inside mt-1">
                        {meterHealth.recent_issues.map((issue, index) => (
                          <li key={index}>{issue}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {meterHealth.recommendations.length > 0 && (
                    <div>
                      <strong>Recommendations:</strong>
                      <ul className="list-disc list-inside mt-1">
                        {meterHealth.recommendations.map((rec, index) => (
                          <li key={index}>{rec}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Meter Maintenance */}
      {activeTab === 'maintenance' && (
        <div className="bg-white p-6 rounded-lg shadow">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Meter Maintenance Information</h3>
          <div className="flex gap-4 mb-4">
            <input
              type="text"
              placeholder="Enter Meter ID"
              value={meterId}
              onChange={(e) => setMeterId(e.target.value)}
              className="border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
            />
            <button
              onClick={handleGetMaintenance}
              disabled={loading || !meterId}
              className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? 'Loading...' : 'Get Maintenance Info'}
            </button>
          </div>

          {meterMaintenance && (
            <div className="bg-gray-50 p-4 rounded-md">
              <h4 className="font-medium mb-2">Maintenance Info for Meter {meterMaintenance.meter_id}</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <p><strong>Last Maintenance:</strong> {new Date(meterMaintenance.last_maintenance).toLocaleDateString()}</p>
                  <p><strong>Next Maintenance:</strong> {new Date(meterMaintenance.next_maintenance_date).toLocaleDateString()}</p>
                  <p><strong>Calibration Due:</strong> {new Date(meterMaintenance.calibration_due_date).toLocaleDateString()}</p>
                  <p><strong>Days Since Maintenance:</strong> {meterMaintenance.days_since_maintenance}</p>
                  <p><strong>Days Until Maintenance:</strong> {meterMaintenance.days_until_maintenance}</p>
                </div>
                <div>
                  <p><strong>Maintenance Priority:</strong>
                    <span className={`ml-2 px-2 py-1 text-xs font-semibold rounded-full ${
                      meterMaintenance.maintenance_priority === 'low' ? 'bg-green-100 text-green-800' :
                      meterMaintenance.maintenance_priority === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                      meterMaintenance.maintenance_priority === 'high' ? 'bg-orange-100 text-orange-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {meterMaintenance.maintenance_priority}
                    </span>
                  </p>
                  <p><strong>Maintenance History Count:</strong> {meterMaintenance.maintenance_history_count}</p>
                  <p><strong>Average Interval:</strong> {meterMaintenance.average_maintenance_interval_days} days</p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Update Meter Modal */}
      {selectedMeter && (
        <div className="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50">
          <div className="relative top-20 mx-auto p-5 border w-11/12 md:w-3/4 lg:w-1/2 shadow-lg rounded-md bg-white">
            <div className="mt-3">
              <h3 className="text-lg font-medium text-gray-900 mb-4">Update Meter {selectedMeter.meter_id}</h3>
              <form onSubmit={handleUpdate} className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Firmware Version</label>
                    <input
                      type="text"
                      value={updateForm.firmware_version || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, firmware_version: e.target.value }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Status</label>
                    <select
                      value={updateForm.status || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, status: e.target.value }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    >
                      <option value="">Select Status</option>
                      <option value="online">Online</option>
                      <option value="offline">Offline</option>
                      <option value="maintenance">Maintenance</option>
                      <option value="error">Error</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Latitude</label>
                    <input
                      type="number"
                      step="any"
                      value={updateForm.latitude || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, latitude: parseFloat(e.target.value) }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Longitude</label>
                    <input
                      type="number"
                      step="any"
                      value={updateForm.longitude || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, longitude: parseFloat(e.target.value) }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="block text-sm font-medium text-gray-700">Address</label>
                    <input
                      type="text"
                      value={updateForm.address || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, address: e.target.value }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Zone</label>
                    <input
                      type="text"
                      value={updateForm.zone || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, zone: e.target.value }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700">Communication Type</label>
                    <select
                      value={updateForm.communication_type || ''}
                      onChange={(e) => setUpdateForm(prev => ({ ...prev, communication_type: e.target.value }))}
                      className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                    >
                      <option value="">Select Type</option>
                      <option value="GPRS">GPRS</option>
                      <option value="LoRaWAN">LoRaWAN</option>
                      <option value="Ethernet">Ethernet</option>
                      <option value="WiFi">WiFi</option>
                    </select>
                  </div>
                </div>
                <div className="flex justify-end space-x-2">
                  <button
                    type="button"
                    onClick={() => setSelectedMeter(null)}
                    className="bg-gray-500 text-white px-4 py-2 rounded-md hover:bg-gray-600"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={loading}
                    className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50"
                  >
                    {loading ? 'Updating...' : 'Update Meter'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}