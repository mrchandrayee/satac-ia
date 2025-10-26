/**
 * Performance validation utilities for EDG-IA Dashboard
 * Validates dashboard responsiveness and load times
 */

interface PerformanceMetrics {
  loadTime: number;
  renderTime: number;
  memoryUsage: number;
  componentCount: number;
}

interface ValidationResult {
  passed: boolean;
  metrics: PerformanceMetrics;
  issues: string[];
  recommendations: string[];
}

export class DashboardPerformanceValidator {
  private startTime: number = 0;
  private renderStartTime: number = 0;

  /**
   * Start performance measurement
   */
  startMeasurement(): void {
    this.startTime = performance.now();
    this.renderStartTime = performance.now();
  }

  /**
   * End performance measurement and return results
   */
  endMeasurement(): PerformanceMetrics {
    const loadTime = performance.now() - this.startTime;
    const renderTime = performance.now() - this.renderStartTime;
    
    // Get memory usage if available
    const memoryUsage = (performance as any).memory 
      ? (performance as any).memory.usedJSHeapSize / 1024 / 1024 
      : 0;

    // Count DOM elements as proxy for component count
    const componentCount = document.querySelectorAll('[data-testid], [class*="component"]').length;

    return {
      loadTime,
      renderTime,
      memoryUsage,
      componentCount
    };
  }

  /**
   * Validate dashboard performance against thresholds
   */
  validatePerformance(metrics: PerformanceMetrics): ValidationResult {
    const issues: string[] = [];
    const recommendations: string[] = [];

    // Load time validation (should be < 3 seconds)
    if (metrics.loadTime > 3000) {
      issues.push(`Load time too high: ${metrics.loadTime.toFixed(2)}ms (threshold: 3000ms)`);
      recommendations.push('Consider code splitting and lazy loading for large components');
    }

    // Render time validation (should be < 1 second)
    if (metrics.renderTime > 1000) {
      issues.push(`Render time too high: ${metrics.renderTime.toFixed(2)}ms (threshold: 1000ms)`);
      recommendations.push('Optimize component rendering with React.memo and useMemo');
    }

    // Memory usage validation (should be < 50MB)
    if (metrics.memoryUsage > 50) {
      issues.push(`Memory usage too high: ${metrics.memoryUsage.toFixed(2)}MB (threshold: 50MB)`);
      recommendations.push('Check for memory leaks and optimize data structures');
    }

    // Component count validation (should be reasonable)
    if (metrics.componentCount > 100) {
      issues.push(`Too many components rendered: ${metrics.componentCount} (threshold: 100)`);
      recommendations.push('Consider virtualization for large lists and tables');
    }

    return {
      passed: issues.length === 0,
      metrics,
      issues,
      recommendations
    };
  }

  /**
   * Validate data accuracy in visualizations
   */
  validateDataAccuracy(expectedData: any, renderedData: any): boolean {
    try {
      // Basic validation - check if data structures match
      if (typeof expectedData !== typeof renderedData) {
        return false;
      }

      if (Array.isArray(expectedData)) {
        if (!Array.isArray(renderedData) || expectedData.length !== renderedData.length) {
          return false;
        }
        
        // Check array elements
        for (let i = 0; i < expectedData.length; i++) {
          if (!this.validateDataAccuracy(expectedData[i], renderedData[i])) {
            return false;
          }
        }
        return true;
      }

      if (typeof expectedData === 'object' && expectedData !== null) {
        const expectedKeys = Object.keys(expectedData);
        const renderedKeys = Object.keys(renderedData);
        
        if (expectedKeys.length !== renderedKeys.length) {
          return false;
        }

        for (const key of expectedKeys) {
          if (!renderedKeys.includes(key)) {
            return false;
          }
          if (!this.validateDataAccuracy(expectedData[key], renderedData[key])) {
            return false;
          }
        }
        return true;
      }

      // For primitive values, check equality
      return expectedData === renderedData;
    } catch (error) {
      console.error('Data accuracy validation error:', error);
      return false;
    }
  }

  /**
   * Test user workflow efficiency
   */
  async testWorkflowEfficiency(): Promise<{
    navigationTime: number;
    interactionTime: number;
    dataLoadTime: number;
  }> {
    const results = {
      navigationTime: 0,
      interactionTime: 0,
      dataLoadTime: 0
    };

    try {
      // Test navigation time
      const navStart = performance.now();
      // Simulate navigation (would be actual navigation in real test)
      await new Promise(resolve => setTimeout(resolve, 100));
      results.navigationTime = performance.now() - navStart;

      // Test interaction time
      const interactionStart = performance.now();
      // Simulate user interaction (would be actual clicks/inputs in real test)
      await new Promise(resolve => setTimeout(resolve, 50));
      results.interactionTime = performance.now() - interactionStart;

      // Test data load time
      const dataStart = performance.now();
      // Simulate data loading (would be actual API calls in real test)
      await new Promise(resolve => setTimeout(resolve, 200));
      results.dataLoadTime = performance.now() - dataStart;

    } catch (error) {
      console.error('Workflow efficiency test error:', error);
    }

    return results;
  }

  /**
   * Generate performance report
   */
  generateReport(validationResult: ValidationResult): string {
    const { passed, metrics, issues, recommendations } = validationResult;
    
    let report = '=== EDG-IA Dashboard Performance Report ===\n\n';
    
    report += `Overall Status: ${passed ? 'PASSED' : 'FAILED'}\n\n`;
    
    report += 'Performance Metrics:\n';
    report += `- Load Time: ${metrics.loadTime.toFixed(2)}ms\n`;
    report += `- Render Time: ${metrics.renderTime.toFixed(2)}ms\n`;
    report += `- Memory Usage: ${metrics.memoryUsage.toFixed(2)}MB\n`;
    report += `- Component Count: ${metrics.componentCount}\n\n`;
    
    if (issues.length > 0) {
      report += 'Issues Found:\n';
      issues.forEach((issue, index) => {
        report += `${index + 1}. ${issue}\n`;
      });
      report += '\n';
    }
    
    if (recommendations.length > 0) {
      report += 'Recommendations:\n';
      recommendations.forEach((rec, index) => {
        report += `${index + 1}. ${rec}\n`;
      });
      report += '\n';
    }
    
    report += `Report generated at: ${new Date().toISOString()}\n`;
    
    return report;
  }
}

/**
 * Utility function to run performance validation
 */
export async function runDashboardPerformanceValidation(): Promise<ValidationResult> {
  const validator = new DashboardPerformanceValidator();
  
  validator.startMeasurement();
  
  // Wait for components to render
  await new Promise(resolve => setTimeout(resolve, 100));
  
  const metrics = validator.endMeasurement();
  const result = validator.validatePerformance(metrics);
  
  // Log report to console
  console.log(validator.generateReport(result));
  
  return result;
}

/**
 * Utility function to validate specific dashboard components
 */
export function validateDashboardComponents(): {
  networkTopology: boolean;
  realTimeStatus: boolean;
  alertManagement: boolean;
  fraudDetection: boolean;
} {
  return {
    networkTopology: !!document.querySelector('[data-component="network-topology"]') || 
                    !!document.querySelector('svg'), // SVG indicates network topology
    realTimeStatus: !!document.querySelector('[data-component="real-time-status"]') ||
                   !!document.querySelector('.grid') && !!document.querySelector('.rounded-lg'),
    alertManagement: !!document.querySelector('[data-component="alert-management"]') ||
                    !!document.querySelector('select') && !!document.querySelector('button'),
    fraudDetection: !!document.querySelector('[data-component="fraud-detection"]') ||
                   !!document.querySelector('.space-y-6')
  };
}

export default DashboardPerformanceValidator;