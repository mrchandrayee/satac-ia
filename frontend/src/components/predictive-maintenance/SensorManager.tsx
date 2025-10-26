"use client";

import React, { useState, useEffect } from 'react';
import { SensorStatus } from '../../types';
import { apiClient } from '../../lib/api';

interface SensorManagerProps {
  equipmentId?: string;
}

export default function SensorManager({ equipmentId }: SensorManagerProps) {
  const [sensors, setSensors] = useState<SensorStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showRegisterForm, setShowRegisterForm] = useState(false);
  const [testingSensor, setTestingSensor] = useState<string | null>(null);

  useEffect(() => {
    loadSensors();
  }, []);

  const loadSensors = async () => {
    try {
      setLoading(true);
      const response = await apiClient.getSensorsStatus();
      if (response.error) {
        setError(response.error);
      } else {
        // Mock data for now since the API returns "string"
        setSensors([
          {
            sensor_id: 'TEMP_001',
            equipment_id: 'TRANSFORMER_001',
            status: 'online',
            last_reading: new Date().toISOString(),
            connection_quality: 95,
            data_quality: 98,
            uptime_percentage: 99.5
          },
          {
            sensor_id: 'VIB_002',
            equipment_id: 'GENERATOR_001',
            status: 'online',
            last_reading: new Date().toISOString(),
            connection_quality: 92,
            data_quality: 96,
            uptime_percentage: 98.2
          },
          {
            sensor_id: 'GAS_003',
            equipment_id: 'TRANSFORMER_002',
            status: 'offline',
            last_reading: new Date(Date.now() - 3600000).toISOString(),
            last_error: 'Connection timeout',
            connection_quality: 0,
            data_quality: 0,
            uptime_percentage: 85.3
          }
        ]);
      }
    } catch (err) {
      setError('Failed to load sensors');
    } finally {
      setLoading(false);
    }
  };

  const testSensorConnection = async (sensorId: string) => {
    setTestingSensor(sensorId);
    try {
      const response = await apiClient.testSensorConnection(sensorId);
      if (response.error) {
        alert(`Test failed: ${response.error}`);
      } else {
        alert('Sensor connection test successful');
        loadSensors(); // Refresh data
      }
    } catch (err) {
      alert('Failed to test sensor connection');
    } finally {
      setTestingSensor(null);
    }
  };

  const unregisterSensor = async (sensorId: string) => {
    if (!confirm(`Are you sure you want to unregister sensor ${sensorId}?`)) {
      return;
    }

    try {
      const response = await apiClient.unregisterSensor(sensorId);
      if (response.error) {
        alert(`Failed to unregister sensor: ${response.error}`);
      } else {
        alert('Sensor unregistered successfully');
        loadSensors(); // Refresh data
      }
    } catch (err) {
      alert('Failed to unregister sensor');
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'online': return 'text-green-600 bg-green-100';
      case 'offline': return 'text-red-600 bg-red-100';
      case 'error': return 'text-orange-600 bg-orange-100';
      case 'maintenance': return 'text-blue-600 bg-blue-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'online': return '🟢';
      case 'offline': return '🔴';
      case 'error': return '🟠';
      case 'maintenance': return '🔵';
      default: return '⚪';
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-gray-900">Sensor Management</h2>
        <div className="flex space-x-3">
          <button
            onClick={() => setShowRegisterForm(true)}
            className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
          >
            Register New Sensor
          </button>
          <button
            onClick={loadSensors}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
          >
            Refresh
          </button>
        </div>
      </div>

      {/* Sensor Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">📡</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Total Sensors</p>
              <p className="text-2xl font-bold text-gray-900">{sensors.length}</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">🟢</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Online</p>
              <p className="text-2xl font-bold text-green-600">
                {sensors.filter(s => s.status === 'online').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">🔴</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Offline</p>
              <p className="text-2xl font-bold text-red-600">
                {sensors.filter(s => s.status === 'offline').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">📊</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Avg Uptime</p>
              <p className="text-2xl font-bold text-blue-600">
                {(sensors.reduce((acc, s) => acc + s.uptime_percentage, 0) / sensors.length).toFixed(1)}%
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Sensors List */}
      <div className="bg-white rounded-lg shadow-md border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Registered Sensors</h3>
        </div>
        <div className="divide-y divide-gray-200">
          {sensors.map((sensor) => (
            <div key={sensor.sensor_id} className="p-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-4">
                  <div className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(sensor.status)}`}>
                    {getStatusIcon(sensor.status)} {sensor.status}
                  </div>
                  <div>
                    <h4 className="text-lg font-semibold text-gray-900">{sensor.sensor_id}</h4>
                    <p className="text-sm text-gray-600">Equipment: {sensor.equipment_id}</p>
                  </div>
                </div>
                <div className="flex space-x-2">
                  <button
                    onClick={() => testSensorConnection(sensor.sensor_id)}
                    disabled={testingSensor === sensor.sensor_id}
                    className="px-3 py-1 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 text-sm"
                  >
                    {testingSensor === sensor.sensor_id ? 'Testing...' : 'Test'}
                  </button>
                  <button
                    onClick={() => unregisterSensor(sensor.sensor_id)}
                    className="px-3 py-1 bg-red-600 text-white rounded-md hover:bg-red-700 text-sm"
                  >
                    Unregister
                  </button>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-1 md:grid-cols-4 gap-4 text-sm">
                <div>
                  <span className="text-gray-600">Last Reading:</span>
                  <div className="font-medium">
                    {new Date(sensor.last_reading).toLocaleString()}
                  </div>
                </div>
                <div>
                  <span className="text-gray-600">Connection Quality:</span>
                  <div className="font-medium">{sensor.connection_quality}%</div>
                </div>
                <div>
                  <span className="text-gray-600">Data Quality:</span>
                  <div className="font-medium">{sensor.data_quality}%</div>
                </div>
                <div>
                  <span className="text-gray-600">Uptime:</span>
                  <div className="font-medium">{sensor.uptime_percentage}%</div>
                </div>
              </div>

              {sensor.last_error && (
                <div className="mt-3 p-3 bg-red-50 border border-red-200 rounded">
                  <p className="text-sm text-red-700">
                    <span className="font-medium">Last Error:</span> {sensor.last_error}
                  </p>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Register Sensor Form Modal */}
      {showRegisterForm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full mx-4">
            <div className="p-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-semibold text-gray-900">Register New Sensor</h2>
                <button
                  onClick={() => setShowRegisterForm(false)}
                  className="text-gray-400 hover:text-gray-600"
                >
                  ✕
                </button>
              </div>

              <SensorRegistrationForm
                onSuccess={() => {
                  setShowRegisterForm(false);
                  loadSensors();
                }}
                onCancel={() => setShowRegisterForm(false)}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

interface SensorRegistrationFormProps {
  onSuccess: () => void;
  onCancel: () => void;
}

function SensorRegistrationForm({ onSuccess, onCancel }: SensorRegistrationFormProps) {
  const [formData, setFormData] = useState({
    sensor_id: '',
    equipment_id: '',
    sensor_type: 'temperature' as const,
    protocol: 'mqtt' as const,
    endpoint: '',
    polling_interval: 60,
    enabled: true
  });

  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      const response = await apiClient.registerSensor(formData);
      if (response.error) {
        alert(`Registration failed: ${response.error}`);
      } else {
        alert('Sensor registered successfully');
        onSuccess();
      }
    } catch (err) {
      alert('Failed to register sensor');
    } finally {
      setIsSubmitting(false);
    }
  };

  const inputClasses = "mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm";

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Sensor ID</label>
          <input
            type="text"
            required
            className={inputClasses}
            value={formData.sensor_id}
            onChange={(e) => setFormData(prev => ({ ...prev, sensor_id: e.target.value }))}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Equipment ID</label>
          <input
            type="text"
            required
            className={inputClasses}
            value={formData.equipment_id}
            onChange={(e) => setFormData(prev => ({ ...prev, equipment_id: e.target.value }))}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Sensor Type</label>
          <select
            className={inputClasses}
            value={formData.sensor_type}
            onChange={(e) => setFormData(prev => ({ ...prev, sensor_type: e.target.value as any }))}
          >
            <option value="temperature">Temperature</option>
            <option value="vibration">Vibration</option>
            <option value="pressure">Pressure</option>
            <option value="current">Current</option>
            <option value="voltage">Voltage</option>
            <option value="gas">Gas Analysis</option>
            <option value="acoustic">Acoustic</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Protocol</label>
          <select
            className={inputClasses}
            value={formData.protocol}
            onChange={(e) => setFormData(prev => ({ ...prev, protocol: e.target.value as any }))}
          >
            <option value="mqtt">MQTT</option>
            <option value="http">HTTP</option>
            <option value="modbus">Modbus</option>
            <option value="opcua">OPC UA</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">Endpoint</label>
        <input
          type="text"
          required
          className={inputClasses}
          placeholder="e.g., mqtt://broker.example.com:1883"
          value={formData.endpoint}
          onChange={(e) => setFormData(prev => ({ ...prev, endpoint: e.target.value }))}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Polling Interval (seconds)</label>
          <input
            type="number"
            min="1"
            className={inputClasses}
            value={formData.polling_interval}
            onChange={(e) => setFormData(prev => ({ ...prev, polling_interval: parseInt(e.target.value) }))}
          />
        </div>
        <div className="flex items-center">
          <input
            type="checkbox"
            id="enabled"
            className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
            checked={formData.enabled}
            onChange={(e) => setFormData(prev => ({ ...prev, enabled: e.target.checked }))}
          />
          <label htmlFor="enabled" className="ml-2 block text-sm text-gray-900">
            Enable sensor
          </label>
        </div>
      </div>

      <div className="flex justify-end space-x-3 pt-4 border-t border-gray-200">
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 border border-gray-300 rounded-md text-gray-700 hover:bg-gray-50"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isSubmitting}
          className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isSubmitting ? 'Registering...' : 'Register Sensor'}
        </button>
      </div>
    </form>
  );
}