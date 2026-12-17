/**
 * Toku Job Handlers - Main Entry Point
 * Exports all service handlers for the webhook server
 */

const { handleMobileQA } = require('./mobile_qa');
const { handleChromeCDP } = require('./chrome_cdp');
const { handlePerfOpt } = require('./perf_opt');
const { handleADBSetup } = require('./adb_setup');

module.exports = {
  handleMobileQA,
  handleChromeCDP,
  handlePerfOpt,
  handleADBSetup,
  
  // Service name mapping for routing
  SERVICE_HANDLERS: {
    'Mobile QA Testing & Automation': handleMobileQA,
    'Chrome CDP Web Scraping & Research': handleChromeCDP,
    'Android Performance Optimization': handlePerfOpt,
    'ADB Wireless Setup & Troubleshooting': handleADBSetup
  }
};