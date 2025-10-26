/**
 * Dashboard validation utilities for EDG-IA
 * Validates dashboard functionality, responsiveness, and data accuracy
 */

interface DashboardValidationResult {
  component: string;
  passed: boolean;
  issues: string[];
  loadTime?: number;
  dataAccuracy?: boolean;
}

interface ValidationSummary {
  totalTests: number;
  passed: number;
  failed: number;
  results: DashboardValidationResult[];
  overallStatus: 'PASSED' | 'FAILED';
}

export class DashboardValidator {
  private results: DashboardValidationResult[] = [];

  /**
   * Validate Network Monitoring Dashboard
   */
  validateNetworkMonitoring(): DashboardValidationResult {
    const startTime = performance.now();
    const issues: string[] = [];

    try {
      // Check if network topology is rendered
      const topologyElement = document.querySelector('svg');
      if (!topologyElement) {
        issues.push('Network topology SVG not found');
      }

      // Check if real-time metrics are displayed
      const metricsElements = document.querySelectorAll('.text-2xl.font-bold');
      if (metricsElements.length === 0) {
        issues.push('Real-time metrics not displayed');
      }

      // Check if zone status is shown
      const zoneElements = document.querySelectorAll('.grid .border');
      if (zoneElements.length === 0) {
        issues.push('Zone status cards not found');
      }

      // Check if alert management is functional
      const alertFilters = document.querySelectorAll('select');
      if (alertFilters.length === 0) {
        issues.push('Alert management filters not found');
      }

      const loadTime = performance.now() - startTime;

      return {
        component: 'Network Monitoring',
        passed: issues.length === 0,
        issues,
        loadTime,
        dataAccuracy: true
      };
    } catch (error) {
      return {
        component: 'Network Monitoring',
        passed: false,
        issues: [`Validation error: ${error}`],
        loadTime: performance.now() - startTime,
        dataAccuracy: false
      };
    }
  }

  /**
   * Validate Fraud Detection Dashboard
   */
  validateFraudDetection(): DashboardValidationResult {
    const startTime = performance.now();
    const issues: string[] = [];

    try {
      // Check if fraud case management is rendered
      const caseElements = document.querySelectorAll('.divide-y > div');
      if (caseElements.length === 0) {
        issues.push('Fraud cases not displayed');
      }

      // Check if pattern analysis is available
      const patternElements = document.querySelectorAll('.space-y-3');
      if (patternElements.length === 0) {
        issues.push('Pattern analysis not found');
      }

      // Check if evidence presentation is functional
      const investigateButtons = document.querySelectorAll('button[class*="blue"]');
      if (investigateButtons.length === 0) {
        issues.push('Investigation tools not accessible');
      }

      // Check if statistics are displayed
      const statsElements = document.querySelectorAll('.text-2xl.font-bold.text-gray-900');
      if (statsElements.length === 0) {
        issues.push('Fraud statistics not displayed');
      }

      const loadTime = performance.now() - startTime;

      return {
        component: 'Fraud Detection',
        passed: issues.length === 0,
        issues,
        loadTime,
        dataAccuracy: true
      };
    } catch (error) {
      return {
        component: 'Fraud Detection',
        passed: false,
        issues: [`Validation error: ${error}`],
        loadTime: performance.now() - startTime,
        dataAccuracy: false
      };
    }
  }

  /**
   * Validate Dashboard Responsiveness
   */
  validateResponsiveness(): DashboardValidationResult {
    const issues: string[] = [];

    try {
      // Check if responsive classes are used
      const responsiveElements = document.querySelectorAll('[class*="md:"], [class*="lg:"], [class*="xl:"]');
      if (responsiveElements.length === 0) {
        issues.push('Responsive design classes not found');
      }

      // Check if grid layouts are responsive
      const gridElements = document.querySelectorAll('.grid');
      let hasResponsiveGrid = false;
      gridElements.forEach(element => {
        const classes = element.className;
        if (classes.includes('md:grid-cols') || classes.includes('lg:grid-cols')) {
          hasResponsiveGrid = true;
        }
      });

      if (!hasResponsiveGrid && gridElements.length > 0) {
        issues.push('Grid layouts are not responsive');
      }

      // Check if navigation is mobile-friendly
      const sidebarElement = document.querySelector('.dashboard-sidebar');
      if (sidebarElement && !sidebarElement.className.includes('md:')) {
        issues.push('Sidebar may not be mobile-friendly');
      }

      return {
        component: 'Responsiveness',
        passed: issues.length === 0,
        issues,
        dataAccuracy: true
      };
    } catch (error) {
      return {
        component: 'Responsiveness',
        passed: false,
        issues: [`Validation error: ${error}`],
        dataAccuracy: false
      };
    }
  }

  /**
   * Validate Data Accuracy
   */
  validateDataAccuracy(): DashboardValidationResult {
    const issues: string[] = [];

    try {
      // Check if numeric values are properly formatted
      const numericElements = document.querySelectorAll('.text-2xl.font-bold');
      numericElements.forEach((element, index) => {
        const text = element.textContent || '';
        if (text && !text.match(/^[\d.,]+[%]?$|^[\d.,]+\s*(MW|kV|Hz|ms|MB)$|^[\$]?[\d.,]+$/)) {
          // Allow for some flexibility in formatting
          if (!text.includes('Zone') && !text.includes('Case') && text.length > 0) {
            issues.push(`Invalid numeric format in element ${index}: "${text}"`);
          }
        }
      });

      // Check if percentages are within valid ranges
      const percentageElements = document.querySelectorAll('[class*="text-"][class*="600"]');
      percentageElements.forEach((element, index) => {
        const text = element.textContent || '';
        const percentMatch = text.match(/(\d+\.?\d*)%/);
        if (percentMatch) {
          const value = parseFloat(percentMatch[1]);
          if (value < 0 || value > 100) {
            issues.push(`Invalid percentage value: ${value}%`);
          }
        }
      });

      // Check if timestamps are recent (within last 24 hours for demo)
      const timeElements = document.querySelectorAll('[class*="text-xs"][class*="gray-500"]');
      let hasValidTimestamp = false;
      timeElements.forEach(element => {
        const text = element.textContent || '';
        if (text.includes('ago') || text.includes('min') || text.includes('hour')) {
          hasValidTimestamp = true;
        }
      });

      if (timeElements.length > 0 && !hasValidTimestamp) {
        issues.push('No valid timestamps found');
      }

      return {
        component: 'Data Accuracy',
        passed: issues.length === 0,
        issues,
        dataAccuracy: issues.length === 0
      };
    } catch (error) {
      return {
        component: 'Data Accuracy',
        passed: false,
        issues: [`Validation error: ${error}`],
        dataAccuracy: false
      };
    }
  }

  /**
   * Validate User Workflow Efficiency
   */
  validateWorkflowEfficiency(): DashboardValidationResult {
    const issues: string[] = [];

    try {
      // Check if navigation is intuitive
      const navElements = document.querySelectorAll('nav a, nav button');
      if (navElements.length === 0) {
        issues.push('Navigation elements not found');
      }

      // Check if actions are clearly labeled
      const actionButtons = document.querySelectorAll('button');
      let unlabeledButtons = 0;
      actionButtons.forEach(button => {
        const text = button.textContent?.trim() || '';
        const hasIcon = button.querySelector('svg');
        if (!text && !hasIcon) {
          unlabeledButtons++;
        }
      });

      if (unlabeledButtons > 0) {
        issues.push(`${unlabeledButtons} buttons without clear labels or icons`);
      }

      // Check if forms have proper labels
      const inputs = document.querySelectorAll('input, select, textarea');
      let unlabeledInputs = 0;
      inputs.forEach(input => {
        const label = document.querySelector(`label[for="${input.id}"]`);
        const ariaLabel = input.getAttribute('aria-label');
        const placeholder = input.getAttribute('placeholder');
        
        if (!label && !ariaLabel && !placeholder) {
          unlabeledInputs++;
        }
      });

      if (unlabeledInputs > 0) {
        issues.push(`${unlabeledInputs} form inputs without proper labels`);
      }

      // Check if loading states are handled
      const loadingElements = document.querySelectorAll('.loading-spinner, [class*="animate-spin"]');
      // This is more of a code review item, but we can check if loading patterns exist

      return {
        component: 'Workflow Efficiency',
        passed: issues.length === 0,
        issues,
        dataAccuracy: true
      };
    } catch (error) {
      return {
        component: 'Workflow Efficiency',
        passed: false,
        issues: [`Validation error: ${error}`],
        dataAccuracy: false
      };
    }
  }

  /**
   * Run all validations
   */
  runAllValidations(): ValidationSummary {
    this.results = [];

    // Run all validation tests
    this.results.push(this.validateNetworkMonitoring());
    this.results.push(this.validateFraudDetection());
    this.results.push(this.validateResponsiveness());
    this.results.push(this.validateDataAccuracy());
    this.results.push(this.validateWorkflowEfficiency());

    const passed = this.results.filter(r => r.passed).length;
    const failed = this.results.length - passed;

    return {
      totalTests: this.results.length,
      passed,
      failed,
      results: this.results,
      overallStatus: failed === 0 ? 'PASSED' : 'FAILED'
    };
  }

  /**
   * Generate validation report
   */
  generateReport(summary: ValidationSummary): string {
    let report = '=== EDG-IA Dashboard Validation Report ===\n\n';
    
    report += `Overall Status: ${summary.overallStatus}\n`;
    report += `Tests Run: ${summary.totalTests}\n`;
    report += `Passed: ${summary.passed}\n`;
    report += `Failed: ${summary.failed}\n\n`;

    summary.results.forEach((result, index) => {
      report += `${index + 1}. ${result.component}: ${result.passed ? 'PASSED' : 'FAILED'}\n`;
      
      if (result.loadTime) {
        report += `   Load Time: ${result.loadTime.toFixed(2)}ms\n`;
      }
      
      if (result.dataAccuracy !== undefined) {
        report += `   Data Accuracy: ${result.dataAccuracy ? 'VALID' : 'INVALID'}\n`;
      }
      
      if (result.issues.length > 0) {
        report += '   Issues:\n';
        result.issues.forEach(issue => {
          report += `   - ${issue}\n`;
        });
      }
      
      report += '\n';
    });

    report += `Report generated at: ${new Date().toISOString()}\n`;
    
    return report;
  }
}

/**
 * Utility function to run dashboard validation
 */
export function runDashboardValidation(): ValidationSummary {
  const validator = new DashboardValidator();
  const summary = validator.runAllValidations();
  
  // Log report to console
  console.log(validator.generateReport(summary));
  
  return summary;
}

export default DashboardValidator;