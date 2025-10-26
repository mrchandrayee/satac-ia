"use client";

import React, { useState } from 'react';
import { SensorData } from '../../types';
import { apiClient } from '../../lib/api';

interface SensorDataFormProps {
  equipmentId?: string;
  onSuccess?: () => void;
  onCancel?: () => void;
}

export default function SensorDataForm({ equipmentId, onSuccess, onCancel }: SensorDataFormProps) {
  const [formData, setFormData] = useState<Partial<SensorData>>({
    equipment_id: equipmentId || '',
    timestamp: new Date().toISOString(),
    voltage_l1: 0,
    voltage_l2: 0,
    voltage_l3: 0,
    current_l1: 0,
    current_l2: 0,
    current_l3: 0,
    active_power: 0,
    reactive_power: 0,
    frequency: 50,
    winding_temp_1: 0,
    winding_temp_2: 0,
    oil_temp_top: 0,
    oil_temp_bottom: 0,
    ambient_temperature: 0,
    vibration_x: 0,
    vibration_y: 0,
    vibration_z: 0,
    bearing_temp_1: 0,
    bearing_temp_2: 0,
    hydrogen_ppm: 0,
    methane_ppm: 0,
    ethane_ppm: 0,
    ethylene_ppm: 0,
    acetylene_ppm: 0,
    carbon_monoxide_ppm: 0,
    carbon_dioxide_ppm: 0,
    insulation_resistance: 0,
    power_factor: 1.0,
    measurement_source: 'api'
  });

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);

    try {
      const response = await apiClient.submitSensorData(formData);
      if (response.error) {
        setError(response.error);
      } else {
        onSuccess?.();
      }
    } catch (err) {
      setError('Failed to submit sensor data');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleInputChange = (field: keyof SensorData, value: string | number) => {
    setFormData(prev => ({
      ...prev,
      [field]: value
    }));
  };

  const inputClasses = "mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm";

  return (
    <div className="bg-white p-6 rounded-lg shadow-md">
      <h2 className="text-xl font-semibold text-gray-900 mb-6">Submit Sensor Data</h2>

      {error && (
        <div className="mb-4 p-3 bg-red-100 border border-red-400 text-red-700 rounded">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Basic Information */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700">Equipment ID</label>
            <input
              type="text"
              required
              className={inputClasses}
              value={formData.equipment_id}
              onChange={(e) => handleInputChange('equipment_id', e.target.value)}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Timestamp</label>
            <input
              type="datetime-local"
              required
              className={inputClasses}
              value={formData.timestamp?.slice(0, 16)}
              onChange={(e) => handleInputChange('timestamp', new Date(e.target.value).toISOString())}
            />
          </div>
        </div>

        {/* Electrical Parameters */}
        <div>
          <h3 className="text-lg font-medium text-gray-900 mb-3">Electrical Parameters</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Voltage L1 (V)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.voltage_l1}
                onChange={(e) => handleInputChange('voltage_l1', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Voltage L2 (V)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.voltage_l2}
                onChange={(e) => handleInputChange('voltage_l2', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Voltage L3 (V)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.voltage_l3}
                onChange={(e) => handleInputChange('voltage_l3', parseFloat(e.target.value))}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Current L1 (A)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.current_l1}
                onChange={(e) => handleInputChange('current_l1', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Current L2 (A)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.current_l2}
                onChange={(e) => handleInputChange('current_l2', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Current L3 (A)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.current_l3}
                onChange={(e) => handleInputChange('current_l3', parseFloat(e.target.value))}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Active Power (W)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.active_power}
                onChange={(e) => handleInputChange('active_power', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Reactive Power (VAR)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.reactive_power}
                onChange={(e) => handleInputChange('reactive_power', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Frequency (Hz)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.frequency}
                onChange={(e) => handleInputChange('frequency', parseFloat(e.target.value))}
              />
            </div>
          </div>
        </div>

        {/* Temperature Parameters */}
        <div>
          <h3 className="text-lg font-medium text-gray-900 mb-3">Temperature Parameters (°C)</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Winding Temp 1</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.winding_temp_1}
                onChange={(e) => handleInputChange('winding_temp_1', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Winding Temp 2</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.winding_temp_2}
                onChange={(e) => handleInputChange('winding_temp_2', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Oil Temp Top</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.oil_temp_top}
                onChange={(e) => handleInputChange('oil_temp_top', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Oil Temp Bottom</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.oil_temp_bottom}
                onChange={(e) => handleInputChange('oil_temp_bottom', parseFloat(e.target.value))}
              />
            </div>
          </div>
        </div>

        {/* Other Parameters */}
        <div>
          <h3 className="text-lg font-medium text-gray-900 mb-3">Other Parameters</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Ambient Temperature (°C)</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.ambient_temperature}
                onChange={(e) => handleInputChange('ambient_temperature', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Power Factor</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                className={inputClasses}
                value={formData.power_factor}
                onChange={(e) => handleInputChange('power_factor', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Insulation Resistance (MΩ)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.insulation_resistance}
                onChange={(e) => handleInputChange('insulation_resistance', parseFloat(e.target.value))}
              />
            </div>
          </div>
        </div>

        {/* Gas Analysis */}
        <div>
          <h3 className="text-lg font-medium text-gray-900 mb-3">Dissolved Gas Analysis (ppm)</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Hydrogen</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.hydrogen_ppm}
                onChange={(e) => handleInputChange('hydrogen_ppm', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Methane</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.methane_ppm}
                onChange={(e) => handleInputChange('methane_ppm', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Ethane</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.ethane_ppm}
                onChange={(e) => handleInputChange('ethane_ppm', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Ethylene</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.ethylene_ppm}
                onChange={(e) => handleInputChange('ethylene_ppm', parseFloat(e.target.value))}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Acetylene</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.acetylene_ppm}
                onChange={(e) => handleInputChange('acetylene_ppm', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Carbon Monoxide</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.carbon_monoxide_ppm}
                onChange={(e) => handleInputChange('carbon_monoxide_ppm', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Carbon Dioxide</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.carbon_dioxide_ppm}
                onChange={(e) => handleInputChange('carbon_dioxide_ppm', parseFloat(e.target.value))}
              />
            </div>
          </div>
        </div>

        {/* Vibration and Bearing Temps */}
        <div>
          <h3 className="text-lg font-medium text-gray-900 mb-3">Vibration & Bearing Temperatures</h3>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Vibration X (mm/s)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.vibration_x}
                onChange={(e) => handleInputChange('vibration_x', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Vibration Y (mm/s)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.vibration_y}
                onChange={(e) => handleInputChange('vibration_y', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Vibration Z (mm/s)</label>
              <input
                type="number"
                step="0.01"
                className={inputClasses}
                value={formData.vibration_z}
                onChange={(e) => handleInputChange('vibration_z', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Bearing Temp 1 (°C)</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.bearing_temp_1}
                onChange={(e) => handleInputChange('bearing_temp_1', parseFloat(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Bearing Temp 2 (°C)</label>
              <input
                type="number"
                step="0.1"
                className={inputClasses}
                value={formData.bearing_temp_2}
                onChange={(e) => handleInputChange('bearing_temp_2', parseFloat(e.target.value))}
              />
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end space-x-3 pt-6 border-t border-gray-200">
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
            {isSubmitting ? 'Submitting...' : 'Submit Sensor Data'}
          </button>
        </div>
      </form>
    </div>
  );
}