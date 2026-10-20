import React, { useState, useEffect, useRef, useCallback } from 'react';
import './index.css';

const rawApiBase = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const API_BASE = rawApiBase.replace(/\/+$/, '');

// ─── Session ID Helper ─────────────────────────────────────────
function getOrCreateSessionId() {
  let sid = sessionStorage.getItem('gst_sess');
  if (!sid) {
    sid = 'sess_' + Math.random().toString(36).slice(2, 10) + '_' + Date.now().toString(36);
    sessionStorage.setItem('gst_sess', sid);
  }
  return sid;
}

// ─── Indian Rupee Formatter ────────────────────────────────────
function formatINR(val) {
  const num = Number(val) || 0;
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(num);
}

// ─── CSV Download Helper ───────────────────────────────────────
function downloadCSV(filename, rows) {
  if (!rows || !rows.length) return;
  const headers = Object.keys(rows[0]);
  const csvContent = [
    headers.join(','),
    ...rows.map(r => headers.map(h => {
      let val = r[h] === null || r[h] === undefined ? '' : String(r[h]);
      if (val.includes(',') || val.includes('"') || val.includes('\n')) {
        val = `"${val.replace(/"/g, '""')}"`;
      }
      return val;
    }).join(','))
  ].join('\n');

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', filename);
  link.click();
}

// ─── Professional SVG Icons ───────────────────────────────────
const Icons = {
  Dashboard: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="9" rx="1" />
      <rect x="14" y="3" width="7" height="5" rx="1" />
      <rect x="14" y="12" width="7" height="9" rx="1" />
      <rect x="3" y="16" width="7" height="5" rx="1" />
    </svg>
  ),
  Inventory: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
      <line x1="12" y1="22.08" x2="12" y2="12" />
    </svg>
  ),
  Reorder: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 4 23 10 17 10" />
      <polyline points="1 20 1 14 7 14" />
      <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
    </svg>
  ),
  Shield: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  ),
  FileText: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  ),
  BarChart: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="20" x2="12" y2="10" />
      <line x1="18" y1="20" x2="18" y2="4" />
      <line x1="6" y1="20" x2="6" y2="16" />
    </svg>
  ),
  Truck: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="1" y="3" width="15" height="13" />
      <polygon points="16 8 20 8 23 11 23 16 16 16 16 8" />
      <circle cx="5.5" cy="18.5" r="2.5" />
      <circle cx="18.5" cy="18.5" r="2.5" />
    </svg>
  ),
  Bell: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  ),
  Settings: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  ),
  Calculator: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="2" width="16" height="20" rx="2" />
      <line x1="8" y1="6" x2="16" y2="6" />
      <line x1="16" y1="14" x2="16" y2="18" />
      <path d="M16 10h.01M12 10h.01M8 10h.01M12 14h.01M8 14h.01M12 18h.01M8 18h.01" />
    </svg>
  ),
  Documents: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
    </svg>
  ),
  Assistant: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  ),
  Search: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  ),
  Send: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  ),
  AlertTriangle: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  ),
  CheckCircle: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
      <polyline points="22 4 12 14.01 9 11.01" />
    </svg>
  ),
  Plus: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="5" x2="12" y2="19" />
      <line x1="5" y1="12" x2="19" y2="12" />
    </svg>
  ),
  Edit: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
    </svg>
  ),
  Download: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </svg>
  ),
  Menu: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="3" y1="12" x2="21" y2="12" />
      <line x1="3" y1="6" x2="21" y2="6" />
      <line x1="3" y1="18" x2="21" y2="18" />
    </svg>
  ),
  Trash: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </svg>
  ),
  ChevronDown: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="6 9 12 15 18 9" />
    </svg>
  ),
  ExternalLink: () => (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
      <polyline points="15 3 21 3 21 9" />
      <line x1="10" y1="14" x2="21" y2="3" />
    </svg>
  ),
};

// ─── Markdown Renderer ─────────────────────────────────────────
function formatInline(str) {
  let s = str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  s = s.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/\*((?!\*)[^*]+)\*/g, '<em>$1</em>');
  s = s.replace(/`([^`]+)`/g, '<code style="font-family:var(--font-mono);background:#EFEFEA;padding:1px 4px;border-radius:3px;">$1</code>');
  return s;
}

function renderSimpleMarkdown(text) {
  if (!text) return null;
  const lines = text.split('\n');
  const elements = [];
  let listItems = [];

  const flushList = (key) => {
    if (listItems.length) {
      elements.push(
        <ul key={`ul-${key}`} style={{ paddingLeft: '20px', margin: '6px 0' }}>
          {listItems.map((li, i) => (
            <li key={i} dangerouslySetInnerHTML={{ __html: li }} style={{ marginBottom: '3px' }} />
          ))}
        </ul>
      );
      listItems = [];
    }
  };

  lines.forEach((line, idx) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList(idx);
      elements.push(<div key={idx} style={{ height: '6px' }} />);
      return;
    }
    if (trimmed.startsWith('## ')) {
      flushList(idx);
      elements.push(<h4 key={idx} style={{ fontSize: '0.9375rem', fontWeight: 700, margin: '12px 0 4px', color: '#292D29' }}>{trimmed.slice(3)}</h4>);
      return;
    }
    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      listItems.push(formatInline(trimmed.slice(2)));
      return;
    }
    flushList(idx);
    elements.push(
      <p key={idx} style={{ marginBottom: '6px' }} dangerouslySetInnerHTML={{ __html: formatInline(trimmed) }} />
    );
  });
  flushList('end');
  return <div>{elements}</div>;
}

// ─── MAIN APPLICATION COMPONENT ────────────────────────────────
export default function App() {
  const [currentView, setCurrentView] = useState('dashboard');
  const [sessionId] = useState(getOrCreateSessionId);
  const [mobileOpen, setMobileOpen] = useState(false);

  // System Health
  const [health, setHealth] = useState({
    status: 'connecting',
    db_connected: false,
    index_loaded: false,
    llm_provider: '',
  });

  // Summary Metrics (Dashboard & Header)
  const [summary, setSummary] = useState({
    total_items: 150,
    total_units: 0,
    total_stock_value: 0.0,
    total_low_stock: 0,
    category_breakdown: [],
    recent_low_stock: [],
  });

  // Inventory Catalog State
  const [inventoryItems, setInventoryItems] = useState([]);
  const [invTotal, setInvTotal] = useState(0);
  const [invCategories, setInvCategories] = useState([]);
  const [invSearch, setInvSearch] = useState('');
  const [invCategoryFilter, setInvCategoryFilter] = useState('');
  const [invLowStockFilter, setInvLowStockFilter] = useState(false);
  const [invLoading, setInvLoading] = useState(false);
  const [invPage, setInvPage] = useState(0);
  const invPageSize = 25;

  // Add / Edit Product Modal State
  const [productModalOpen, setProductModalOpen] = useState(false);
  const [productModalMode, setProductModalMode] = useState('create'); // 'create' | 'edit'
  const [productForm, setProductForm] = useState({
    sku: '',
    name: '',
    category: 'Electronics',
    hsn_code: '8471',
    gst_rate: 18,
    unit_price: 500,
    quantity: 50,
    reorder_level: 10,
    supplier_id: 'SUP-001'
  });

  // Reorder Management State
  const [reorderData, setReorderData] = useState({ total_items_to_reorder: 0, total_estimated_replenishment_cost: 0, recommendations: [] });
  const [reorderLoading, setReorderLoading] = useState(false);
  const [poModalItem, setPoModalItem] = useState(null);
  const [poNotes, setPoNotes] = useState('');

  // GST Intelligence State
  const [gstIssuesData, setGstIssuesData] = useState({ total_issues: 0, critical_count: 0, warning_count: 0, issues: [] });
  const [gstIssuesLoading, setGstIssuesLoading] = useState(false);
  const [resolveModalIssue, setResolveModalIssue] = useState(null);
  const [resolutionNotes, setResolutionNotes] = useState('Classification verified against CBIC Rate Notification 1/2017');
  const [correctedRate, setCorrectedRate] = useState('');

  // Invoices & Validation State
  const [invoicesData, setInvoicesData] = useState({ total_invoices: 0, verified_count: 0, discrepancy_count: 0, invoices: [] });
  const [invoiceValidateModalOpen, setInvoiceValidateModalOpen] = useState(false);
  const [testInvoicePayload, setTestInvoicePayload] = useState({
    invoice_no: 'INV-2026-TEST',
    invoice_date: '2026-10-15',
    party_name: 'Metro Wholesale Co',
    party_gstin: '24AAACM4321D1Z8',
    is_intra_state: false,
    declared_taxable_base: 10000,
    declared_total_tax: 1800,
    declared_grand_total: 11800,
    lines: [
      { sku: 'ELEC-0001', description: 'Wireless Mouse', hsn_code: '8471', quantity: 20, unit_price: 500, taxable_value: 10000, gst_rate: 18, cgst: 0, sgst: 0, igst: 1800, total: 11800 }
    ]
  });
  const [validationReport, setValidationReport] = useState(null);

  // Suppliers State
  const [suppliersData, setSuppliersData] = useState({ total_suppliers: 0, suppliers: [] });

  // Reports & Analytics State
  const [analyticsData, setAnalyticsData] = useState(null);

  // Alerts State
  const [alertsData, setAlertsData] = useState({ total_alerts: 0, alerts: [] });

  // Cross-page Notification State (activity feed)
  const [notifications, setNotifications] = useState([]);

  // Seen tracking so badges reset when user visits a page
  const [seenReorder, setSeenReorder] = useState(false);
  const [seenGstIssues, setSeenGstIssues] = useState(false);
  const [seenAlerts, setSeenAlerts] = useState(false);

  // Settings State
  const [settingsForm, setSettingsForm] = useState({
    business_name: 'Aarav Enterprise Logistics LLP',
    gstin: '27AABCU9603R1ZM',
    state: 'Maharashtra',
    composition_scheme: false,
    turnover_bracket: '1.5Cr - 5Cr',
    default_lead_time_days: 4,
    safety_stock_factor: 0.4,
    audit_logging_enabled: true
  });
  const [settingsSaved, setSettingsSaved] = useState(false);

  // Quick GST Calc modal from table row
  const [calcModalItem, setCalcModalItem] = useState(null);
  const [calcModalQty, setCalcModalQty] = useState(1);
  const [calcModalIntra, setCalcModalIntra] = useState(true);
  const [calcModalResult, setCalcModalResult] = useState(null);

  // Standalone Calculator State
  const [standaloneBase, setStandaloneBase] = useState('1000');
  const [standaloneRate, setStandaloneRate] = useState(18);
  const [standaloneIntra, setStandaloneIntra] = useState(true);
  const [standaloneResult, setStandaloneResult] = useState(null);

  // Official Documents
  const [documents, setDocuments] = useState([]);

  // AI Assistant Chat State
  const [messages, setMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [examples, setExamples] = useState([]);
  const [expandedCitations, setExpandedCitations] = useState({});
  const messagesEndRef = useRef(null);

  // ── Fetch Health & Summary ───────────────────────────────────
  const fetchHealth = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/health`);
      if (res.ok) setHealth(await res.json());
      else setHealth(h => ({ ...h, status: 'degraded' }));
    } catch {
      setHealth(h => ({ ...h, status: 'offline' }));
    }
  }, []);

  const fetchSummary = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/inventory/summary`);
      if (res.ok) {
        const data = await res.json();
        setSummary(data);
      }
    } catch (e) {
      console.warn('Could not fetch summary:', e);
    }
  }, []);

  const fetchInventory = useCallback(async (page = 0) => {
    setInvLoading(true);
    try {
      const params = new URLSearchParams();
      if (invSearch) params.set('search', invSearch);
      if (invCategoryFilter) params.set('category', invCategoryFilter);
      if (invLowStockFilter) params.set('low_stock', 'true');
      params.set('limit', String(invPageSize));
      params.set('skip', String(page * invPageSize));

      const res = await fetch(`${API_BASE}/api/inventory?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setInventoryItems(data.items || []);
        setInvTotal(data.total || 0);
        setInvCategories(data.categories || []);
      }
    } catch (e) {
      console.warn('Could not fetch inventory:', e);
    } finally {
      setInvLoading(false);
    }
  }, [invSearch, invCategoryFilter, invLowStockFilter]);

  const fetchReorder = useCallback(async () => {
    setReorderLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/reorder`);
      if (res.ok) setReorderData(await res.json());
    } catch (e) {
      console.warn('Could not fetch reorder:', e);
    } finally {
      setReorderLoading(false);
    }
  }, []);

  const fetchGstIssues = useCallback(async () => {
    setGstIssuesLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/gst/issues`);
      if (res.ok) setGstIssuesData(await res.json());
    } catch (e) {
      console.warn('Could not fetch GST issues:', e);
    } finally {
      setGstIssuesLoading(false);
    }
  }, []);

  const fetchInvoices = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/invoices`);
      if (res.ok) setInvoicesData(await res.json());
    } catch (e) {
      console.warn('Could not fetch invoices:', e);
    }
  }, []);

  const fetchSuppliers = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/suppliers`);
      if (res.ok) setSuppliersData(await res.json());
    } catch (e) {
      console.warn('Could not fetch suppliers:', e);
    }
  }, []);

  const fetchAnalytics = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/reports/analytics`);
      if (res.ok) setAnalyticsData(await res.json());
    } catch (e) {
      console.warn('Could not fetch analytics:', e);
    }
  }, []);

  const fetchAlerts = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/alerts`);
      if (res.ok) setAlertsData(await res.json());
    } catch (e) {
      console.warn('Could not fetch alerts:', e);
    }
  }, []);

  const fetchSettings = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/settings`);
      if (res.ok) setSettingsForm(await res.json());
    } catch (e) {
      console.warn('Could not fetch settings:', e);
    }
  }, []);

  const fetchDocuments = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/gst/documents`);
      if (res.ok) setDocuments(await res.json());
    } catch (e) {
      console.warn('Could not fetch documents:', e);
    }
  }, []);

  // Add a cross-page notification (activity feed entry)
  const addNotification = useCallback((type, title, message, sku, itemName, severity = 'info') => {
    const notification = {
      id: Date.now(),
      type,
      title,
      message,
      sku,
      itemName,
      severity,
      timestamp: new Date().toISOString(),
      read: false
    };
    setNotifications(prev => [notification, ...prev].slice(0, 50));
  }, []);

  const fetchExamples = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/examples`);
      if (res.ok) {
        const data = await res.json();
        setExamples(data.examples || []);
      }
    } catch (e) {
      console.warn('Could not fetch examples:', e);
    }
  }, []);

  // Initial Load
  useEffect(() => {
    fetchHealth();
    fetchSummary();
    fetchExamples();
    fetchDocuments();
    fetchGstIssues();
    fetchAlerts();
    const interval = setInterval(fetchHealth, 15000);
    return () => clearInterval(interval);
  }, [fetchHealth, fetchSummary, fetchExamples, fetchDocuments, fetchGstIssues, fetchAlerts]);

  // View-based lazy data fetching with badge reset on visit
  useEffect(() => {
    if (currentView === 'inventory') {
      setSeenReorder(false);
      setSeenGstIssues(false);
      setSeenAlerts(false);
      fetchInventory(invPage);
    } else if (currentView === 'reorder') {
      setSeenReorder(true);
      // Reset low stock badge when visiting reorder page
      setSummary(prev => ({ ...prev, total_low_stock: 0, recent_low_stock: [] }));
      fetchReorder();
    } else if (currentView === 'gst_intelligence') {
      setSeenGstIssues(true);
      // Reset GST issues badge when visiting GST page
      setGstIssuesData(prev => ({ ...prev, total_issues: 0 }));
      fetchGstIssues();
    } else if (currentView === 'invoices') {
      fetchInvoices();
    } else if (currentView === 'suppliers') {
      fetchSuppliers();
    } else if (currentView === 'reports') {
      fetchAnalytics();
    } else if (currentView === 'alerts') {
      setSeenAlerts(true);
      // Reset alerts badge when visiting alerts page
      setAlertsData(prev => ({ ...prev, total_alerts: 0 }));
      fetchAlerts();
    } else if (currentView === 'settings') {
      fetchSettings();
    } else if (currentView === 'documents') {
      fetchDocuments();
    }
  }, [currentView, invPage, fetchInventory, fetchReorder, fetchGstIssues, fetchInvoices, fetchSuppliers, fetchAnalytics, fetchAlerts, fetchSettings, fetchDocuments]);

  // Standalone Tax Calculation Effect
  useEffect(() => {
    const base = parseFloat(standaloneBase);
    if (!isNaN(base) && base > 0) {
      fetch(`${API_BASE}/api/calculator/calculate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          base_amount: base,
          gst_rate: standaloneRate,
          intra_state: standaloneIntra,
        }),
      })
        .then(r => r.json())
        .then(setStandaloneResult)
        .catch(console.warn);
    } else {
      setStandaloneResult(null);
    }
  }, [standaloneBase, standaloneRate, standaloneIntra]);

  // Quick Modal Tax Calculator
  const runModalCalc = (item, qty, intra) => {
    if (!item) return;
    const base = Number(item.unit_price) * Number(qty);
    fetch(`${API_BASE}/api/calculator/calculate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        base_amount: base,
        gst_rate: item.gst_rate,
        intra_state: intra,
      }),
    })
      .then(r => r.json())
      .then(setCalcModalResult)
      .catch(console.warn);
  };

  const openCalcModal = (item) => {
    setCalcModalItem(item);
    setCalcModalQty(1);
    setCalcModalIntra(true);
    runModalCalc(item, 1, true);
  };

  // Add / Edit Product Submit
  const handleSaveProduct = async (e) => {
    e.preventDefault();
    try {
      if (productModalMode === 'create') {
        const res = await fetch(`${API_BASE}/api/inventory/items`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(productForm),
        });
        if (res.ok) {
          alert(`Product ${productForm.sku} added successfully.`);
          addNotification(
            'inventory',
            'New Product Added',
            `Product ${productForm.name} (${productForm.sku}) added to inventory.`,
            productForm.sku,
            productForm.name,
            'info'
          );
          setProductModalOpen(false);
          fetchInventory(0);
          fetchSummary();
        } else {
          const err = await res.json();
          alert(`Error creating product: ${err.detail || 'Validation failed'}`);
        }
      } else {
        const res = await fetch(`${API_BASE}/api/inventory/items/${productForm.sku}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(productForm),
        });
        if (res.ok) {
          alert(`Product ${productForm.sku} updated successfully.`);
          addNotification(
            'inventory',
            'Product Updated',
            `Product ${productForm.name} (${productForm.sku}) was updated.`,
            productForm.sku,
            productForm.name,
            'info'
          );
          setProductModalOpen(false);
          fetchInventory(invPage);
          fetchSummary();
        } else {
          const err = await res.json();
          alert(`Error updating product: ${err.detail || 'Validation failed'}`);
        }
      }
    } catch (err) {
      alert('Could not save product: ' + err.message);
    }
  };

  const openEditProduct = (item) => {
    setProductModalMode('edit');
    setProductForm({
      sku: item.sku,
      name: item.name,
      category: item.category,
      hsn_code: item.hsn_code,
      gst_rate: item.gst_rate,
      unit_price: item.unit_price,
      quantity: item.quantity,
      reorder_level: item.reorder_level,
      supplier_id: item.supplier_id || 'SUP-001'
    });
    setProductModalOpen(true);
  };

  const openCreateProduct = () => {
    setProductModalMode('create');
    setProductForm({
      sku: `PROD-${Math.floor(1000 + Math.random() * 9000)}`,
      name: '',
      category: 'Electronics',
      hsn_code: '8471',
      gst_rate: 18,
      unit_price: 1000,
      quantity: 50,
      reorder_level: 10,
      supplier_id: 'SUP-001'
    });
    setProductModalOpen(true);
  };

  // Confirm Purchase Order for Reorder
  const handleApprovePO = async () => {
    if (!poModalItem) return;
    try {
      const res = await fetch(`${API_BASE}/api/reorder/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sku: poModalItem.sku,
          supplier_id: poModalItem.supplier_id,
          order_quantity: poModalItem.suggested_order_qty,
          notes: poNotes || 'Replenishment order approved by inventory manager.'
        }),
      });
      if (res.ok) {
        const data = await res.json();
        alert(data.message);
        addNotification(
          'reorder',
          'Purchase Order Approved',
          `Replenishment order approved for ${poModalItem.name} (${poModalItem.sku}) - ${poModalItem.suggested_order_qty} units.`,
          poModalItem.sku,
          poModalItem.name,
          'warning'
        );
        setPoModalItem(null);
        fetchReorder();
        fetchSummary();
      }
    } catch (err) {
      alert('Failed to approve PO: ' + err.message);
    }
  };

  // Resolve GST Issue
  const handleResolveIssue = async () => {
    if (!resolveModalIssue) return;
    try {
      const res = await fetch(`${API_BASE}/api/gst/issues/${resolveModalIssue.id}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          issue_id: resolveModalIssue.id,
          resolution_notes: resolutionNotes,
          corrected_rate: correctedRate ? parseFloat(correctedRate) : null,
        }),
      });
      if (res.ok) {
        alert(`Issue ${resolveModalIssue.id} resolved and recorded in audit log.`);
        addNotification(
          'gst',
          'GST Issue Resolved',
          `GST issue ${resolveModalIssue.id} for ${resolveModalIssue.item_name} (${resolveModalIssue.sku}) has been resolved.`,
          resolveModalIssue.sku,
          resolveModalIssue.item_name,
          'success'
        );
        setResolveModalIssue(null);
        fetchGstIssues();
      }
    } catch (err) {
      alert('Failed to resolve issue: ' + err.message);
    }
  };

  // Test Invoice Validation
  const handleRunInvoiceValidation = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/invoices/validate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(testInvoicePayload),
      });
      if (res.ok) {
        const data = await res.json();
        setValidationReport(data);
      }
    } catch (err) {
      alert('Error validating invoice: ' + err.message);
    }
  };

  // Save Settings
  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_BASE}/api/settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settingsForm),
      });
      if (res.ok) {
        setSettingsSaved(true);
        setTimeout(() => setSettingsSaved(false), 3000);
      }
    } catch (err) {
      alert('Error saving settings: ' + err.message);
    }
  };

  // ── AI Chat Submit ───────────────────────────────────────────
  const handleSendMessage = async (textToSend) => {
    const q = (textToSend || chatInput).trim();
    if (!q || chatLoading) return;

    setMessages(prev => [...prev, { role: 'user', content: q }]);
    setChatInput('');
    setChatLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, message: q }),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Service unavailable');
      }

      const data = await res.json();
      setMessages(prev => [
        ...prev,
        {
          role: 'bot',
          content: data.answer,
          citations: data.citations || [],
          tools_used: data.tools_used || [],
          latency_ms: data.latency_ms,
        },
      ]);
    } catch (err) {
      setMessages(prev => [
        ...prev,
        {
          role: 'bot',
          content: `⚠️ ${err.message || 'Error communicating with assistant. Please try again.'}`,
          isError: true,
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleClearSession = async () => {
    try {
      await fetch(`${API_BASE}/sessions/${sessionId}`, { method: 'DELETE' });
    } catch (e) {
      console.warn('Session clear error:', e);
    }
    setMessages([]);
  };

  // Auto-scroll chat
  useEffect(() => {
    if (currentView === 'assistant') {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, currentView]);

  return (
    <div className="app-container">
      {/* ══════════════════════════════════════════════════════════
         LEFT SIDEBAR NAVIGATION (Executive Forest Green)
         ══════════════════════════════════════════════════════════ */}
      <aside className={`app-sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-header">
          <div className="brand-block">
            <div className="brand-icon-box">
              <Icons.Shield />
            </div>
            <div className="brand-info">
              <span className="brand-title">GST Inventory AI</span>
              <span className="brand-tag">Business SaaS</span>
            </div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-title">Overview</div>
          <button
            className={`nav-link ${currentView === 'dashboard' ? 'active' : ''}`}
            onClick={() => { setCurrentView('dashboard'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Dashboard /></span>
            <span>Dashboard</span>
          </button>
          <button
            className={`nav-link ${currentView === 'assistant' ? 'active' : ''}`}
            onClick={() => { setCurrentView('assistant'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Assistant /></span>
            <span>AI Assistant</span>
          </button>

          <div className="nav-section-title">Inventory &amp; Operations</div>
          <button
            className={`nav-link ${currentView === 'inventory' ? 'active' : ''}`}
            onClick={() => { setCurrentView('inventory'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Inventory /></span>
            <span>Inventory Catalog</span>
          </button>
          <button
            className={`nav-link ${currentView === 'reorder' ? 'active' : ''}`}
            onClick={() => { setCurrentView('reorder'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Reorder /></span>
            <span>Reorder Management</span>
            {summary.total_low_stock > 0 && (
              <span className="nav-badge-pill">{summary.total_low_stock}</span>
            )}
          </button>
          <button
            className={`nav-link ${currentView === 'suppliers' ? 'active' : ''}`}
            onClick={() => { setCurrentView('suppliers'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Truck /></span>
            <span>Suppliers Directory</span>
          </button>

          <div className="nav-section-title">GST &amp; Invoicing</div>
          <button
            className={`nav-link ${currentView === 'gst_intelligence' ? 'active' : ''}`}
            onClick={() => { setCurrentView('gst_intelligence'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Shield /></span>
            <span>GST Intelligence</span>
            {gstIssuesData.total_issues > 0 && (
              <span className="nav-badge-pill">{gstIssuesData.total_issues}</span>
            )}
          </button>
          <button
            className={`nav-link ${currentView === 'invoices' ? 'active' : ''}`}
            onClick={() => { setCurrentView('invoices'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.FileText /></span>
            <span>Invoices &amp; Validation</span>
          </button>
          <button
            className={`nav-link ${currentView === 'calculator' ? 'active' : ''}`}
            onClick={() => { setCurrentView('calculator'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Calculator /></span>
            <span>Tax Calculator</span>
          </button>
          <button
            className={`nav-link ${currentView === 'documents' ? 'active' : ''}`}
            onClick={() => { setCurrentView('documents'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Documents /></span>
            <span>Official Documents</span>
          </button>

          <div className="nav-section-title">Analytics &amp; Config</div>
          <button
            className={`nav-link ${currentView === 'reports' ? 'active' : ''}`}
            onClick={() => { setCurrentView('reports'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.BarChart /></span>
            <span>Reports &amp; Analytics</span>
          </button>
          <button
            className={`nav-link ${currentView === 'alerts' ? 'active' : ''}`}
            onClick={() => { setCurrentView('alerts'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Bell /></span>
            <span>Alerts &amp; Notices</span>
            {alertsData.total_alerts > 0 && (
              <span className="nav-badge-pill" style={{ backgroundColor: '#B87B14', color: '#FFFFFF' }}>
                {alertsData.total_alerts}
              </span>
            )}
          </button>
          <button
            className={`nav-link ${currentView === 'settings' ? 'active' : ''}`}
            onClick={() => { setCurrentView('settings'); setMobileOpen(false); }}
          >
            <span className="nav-icon"><Icons.Settings /></span>
            <span>Business Settings</span>
          </button>
        </nav>

        {/* Sidebar Footer with Live Connectivity Status */}
        <div className="sidebar-footer">
          <div className="status-widget">
            <div className="status-row">
              <span className="status-indicator">
                <span className={`status-dot ${health.status === 'ok' ? 'ok' : health.status === 'degraded' ? 'degraded' : 'offline'}`} />
                <span>{health.status === 'ok' ? 'System Online' : health.status === 'degraded' ? 'Degraded' : 'Offline'}</span>
              </span>
              <span style={{ fontSize: '0.6875rem', color: '#777A72' }}>v1.0</span>
            </div>

            <div className="status-sub-tags">
              <span className={`sub-tag ${health.db_connected ? 'connected' : ''}`}>
                DB: {health.db_connected ? 'Atlas OK' : 'Down'}
              </span>
              <span className={`sub-tag ${health.index_loaded ? 'connected' : ''}`}>
                RAG: {health.index_loaded ? '1,983 Pgs' : 'Down'}
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* ══════════════════════════════════════════════════════════
         MAIN VIEWPORT
         ══════════════════════════════════════════════════════════ */}
      <div className="main-viewport">
        {/* Top Header Bar */}
        <header className="app-topbar">
          <div className="topbar-left">
            <button className="mobile-menu-btn" onClick={() => setMobileOpen(!mobileOpen)} aria-label="Toggle menu">
              <Icons.Menu />
            </button>
            <div className="breadcrumb-trail">
              <span className="breadcrumb-root">Aarav Enterprise Logistics</span>
              <span className="breadcrumb-sep">/</span>
              <span className="breadcrumb-current">
                {currentView === 'dashboard' && 'Executive Dashboard'}
                {currentView === 'assistant' && 'AI Inventory Assistant'}
                {currentView === 'inventory' && 'Inventory Catalog'}
                {currentView === 'reorder' && 'Reorder Management'}
                {currentView === 'suppliers' && 'Suppliers Directory'}
                {currentView === 'gst_intelligence' && 'GST Intelligence & Issue Audit'}
                {currentView === 'invoices' && 'Invoices & Arithmetic Validation'}
                {currentView === 'calculator' && 'Standalone GST Calculator'}
                {currentView === 'documents' && 'Official CBIC Documents'}
                {currentView === 'reports' && 'Reports & Analytics'}
                {currentView === 'alerts' && 'Actionable Alerts Feed'}
                {currentView === 'settings' && 'Business Profile & Settings'}
              </span>
            </div>
          </div>

          <div className="topbar-right">
            <div className="quick-stats-badge">
              <span>Valuation:</span>
              <strong>{formatINR(summary.total_stock_value)}</strong>
            </div>
            <div className="quick-stats-badge">
              <span>Low Stock:</span>
              <strong style={{ color: summary.total_low_stock > 0 ? '#B87B14' : 'inherit' }}>
                {summary.total_low_stock} items
              </strong>
            </div>
          </div>
        </header>

        {/* Content Body */}
        <main className="content-body">
          {/* ════════════════════════════════════════════════════
             VIEW 1: EXECUTIVE DASHBOARD
             ════════════════════════════════════════════════════ */}
          {currentView === 'dashboard' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Business Overview &amp; Health</h1>
                  <p className="page-subtitle">Real-time inventory valuation, stock risks, and GST compliance monitoring grounded in MongoDB records.</p>
                </div>
                <div className="header-action-group">
                  <button className="btn btn-secondary btn-sm" onClick={openCreateProduct}>
                    <Icons.Plus /> Add Product
                  </button>
                  <button className="btn btn-secondary btn-sm" onClick={() => setCurrentView('gst_intelligence')}>
                    <Icons.Shield /> Review GST Issues ({gstIssuesData.total_issues})
                  </button>
                  <button className="btn btn-primary btn-sm" onClick={() => setCurrentView('assistant')}>
                    <Icons.Assistant /> Ask AI Assistant
                  </button>
                </div>
              </div>

              {/* KPI Cards Row */}
              <div className="kpi-row">
                <div className="kpi-card">
                  <div className="kpi-header">
                    <span className="kpi-label">Inventory Valuation</span>
                    <div className="kpi-icon emerald"><Icons.Calculator /></div>
                  </div>
                  <div className="kpi-val">{formatINR(summary.total_stock_value)}</div>
                  <div className="kpi-subtext">Across {summary.total_units} total units in warehouse</div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-header">
                    <span className="kpi-label">Catalog SKUs</span>
                    <div className="kpi-icon forest"><Icons.Inventory /></div>
                  </div>
                  <div className="kpi-val">{summary.total_items}</div>
                  <div className="kpi-subtext">Active distinct product records</div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-header">
                    <span className="kpi-label">Low Stock Alerts</span>
                    <div className="kpi-icon amber"><Icons.AlertTriangle /></div>
                  </div>
                  <div className="kpi-val" style={{ color: summary.total_low_stock > 0 ? '#B87B14' : 'inherit' }}>
                    {summary.total_low_stock}
                  </div>
                  <div className="kpi-subtext">Items at or below reorder threshold</div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-header">
                    <span className="kpi-label">GST Issues Requiring Review</span>
                    <div className="kpi-icon amber"><Icons.Shield /></div>
                  </div>
                  <div className="kpi-val" style={{ color: gstIssuesData.critical_count > 0 ? '#B94A48' : 'inherit' }}>
                    {gstIssuesData.total_issues}
                  </div>
                  <div className="kpi-subtext">{gstIssuesData.critical_count} Critical · {gstIssuesData.warning_count} Warnings</div>
                </div>
              </div>

              {/* Critical GST Issues Callout Panel */}
              {gstIssuesData.total_issues > 0 && (
                <div className="panel" style={{ borderLeft: '4px solid #B87B14' }}>
                  <div className="panel-header">
                    <span className="panel-title" style={{ color: '#B87B14' }}>
                      <Icons.AlertTriangle />
                      Actionable GST &amp; HSN Compliance Findings ({gstIssuesData.total_issues})
                    </span>
                    <button className="btn btn-secondary btn-sm" onClick={() => setCurrentView('gst_intelligence')}>
                      Open Full Issue Desk →
                    </button>
                  </div>
                  <div className="panel-body no-padding">
                    <div className="table-responsive">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Severity</th>
                            <th>SKU</th>
                            <th>Product Name</th>
                            <th>Category</th>
                            <th>Detected Issue</th>
                            <th>Recommended Action</th>
                          </tr>
                        </thead>
                        <tbody>
                          {gstIssuesData.issues.slice(0, 4).map((issue, idx) => (
                            <tr key={idx}>
                              <td>
                                <span className={`status-tag ${issue.severity === 'CRITICAL' ? 'out-of-stock' : 'low-stock'}`}>
                                  {issue.severity}
                                </span>
                              </td>
                              <td><span className="sku-badge">{issue.sku}</span></td>
                              <td style={{ fontWeight: 600 }}>{issue.item_name}</td>
                              <td>{issue.category}</td>
                              <td style={{ color: '#B94A48', fontSize: '0.75rem' }}>{issue.issue_type}</td>
                              <td style={{ fontSize: '0.75rem' }}>{issue.recommended_action}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}

              {/* Urgent Restock Items Panel */}
              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">
                    <Icons.AlertTriangle />
                    Urgent Low-Stock Items Requiring Reorder
                  </span>
                  <button className="btn btn-secondary btn-sm" onClick={() => setCurrentView('reorder')}>
                    Manage All Reorders ({summary.total_low_stock}) →
                  </button>
                </div>
                <div className="panel-body no-padding">
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>SKU</th>
                          <th>Product Name</th>
                          <th>Category</th>
                          <th className="num-align">Current Stock</th>
                          <th className="num-align">Reorder Level</th>
                          <th className="num-align">Unit Price</th>
                          <th>Status</th>
                          <th className="num-align">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {summary.recent_low_stock && summary.recent_low_stock.length > 0 ? (
                          summary.recent_low_stock.map((item, idx) => {
                            const isOut = item.quantity === 0;
                            return (
                              <tr key={idx}>
                                <td><span className="sku-badge">{item.sku}</span></td>
                                <td style={{ fontWeight: 600 }}>{item.name}</td>
                                <td>{item.category}</td>
                                <td className="num-align" style={{ fontWeight: 700, color: isOut ? '#B94A48' : '#B87B14' }}>
                                  {item.quantity} units
                                </td>
                                <td className="num-align">{item.reorder_level} units</td>
                                <td className="num-align">{formatINR(item.unit_price)}</td>
                                <td>
                                  <span className={`status-tag ${isOut ? 'out-of-stock' : 'low-stock'}`}>
                                    {isOut ? 'Out of Stock' : 'Low Stock'}
                                  </span>
                                </td>
                                <td className="num-align">
                                  <button
                                    className="btn btn-secondary btn-sm"
                                    onClick={() => openCalcModal(item)}
                                    title="Calculate GST for selling this product"
                                  >
                                    Calc Tax
                                  </button>
                                </td>
                              </tr>
                            );
                          })
                        ) : (
                          <tr>
                            <td colSpan="8" style={{ textAlign: 'center', padding: '24px', color: '#777A72' }}>
                              All items are comfortably above their reorder levels.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>

              {/* Category Breakdown Grid */}
              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">Category Stock Valuation &amp; Unit Breakdown</span>
                </div>
                <div className="panel-body">
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '14px' }}>
                    {summary.category_breakdown && summary.category_breakdown.map((cat, i) => (
                      <div
                        key={i}
                        style={{
                          border: '1px solid var(--border-subtle)',
                          borderRadius: 'var(--radius-sm)',
                          padding: '12px 14px',
                          backgroundColor: '#FAF9F5',
                        }}
                      >
                        <div style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                          {cat.category}
                        </div>
                        <div style={{ fontSize: '1.125rem', fontWeight: 700, margin: '4px 0', color: 'var(--brand-primary)' }}>
                          {formatINR(cat.stock_value)}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: '#777A72' }}>
                          {cat.items} SKUs · {cat.units} total units
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 2: INVENTORY CATALOG (SEARCH / FILTER / CRUD)
             ════════════════════════════════════════════════════ */}
          {currentView === 'inventory' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Inventory Catalog</h1>
                  <p className="page-subtitle">Master product list with HSN codes, verified GST rates, supplier mapping, and stock status.</p>
                </div>
                <div className="header-action-group">
                  <button className="btn btn-primary btn-sm" onClick={openCreateProduct}>
                    <Icons.Plus /> Add New Product
                  </button>
                  <button className="btn btn-secondary btn-sm" onClick={() => downloadCSV('inventory_catalog.csv', inventoryItems)}>
                    <Icons.Download /> Export Catalog
                  </button>
                </div>
              </div>

              {/* Controls Bar */}
              <div className="controls-bar">
                <div className="search-input-box">
                  <span className="search-icon"><Icons.Search /></span>
                  <input
                    type="text"
                    id="inventory-search-field"
                    className="search-field"
                    placeholder="Search by SKU, name, HSN code, or category..."
                    value={invSearch}
                    onChange={(e) => { setInvSearch(e.target.value); setInvPage(0); }}
                  />
                </div>

                <div className="filter-pills-row">
                  <button
                    className={`filter-pill ${invCategoryFilter === '' ? 'active' : ''}`}
                    onClick={() => { setInvCategoryFilter(''); setInvPage(0); }}
                  >
                    All Categories ({invTotal})
                  </button>
                  {invCategories.map((cat, i) => (
                    <button
                      key={i}
                      className={`filter-pill ${invCategoryFilter === cat ? 'active' : ''}`}
                      onClick={() => { setInvCategoryFilter(cat); setInvPage(0); }}
                    >
                      {cat}
                    </button>
                  ))}
                  <button
                    className={`filter-pill ${invLowStockFilter ? 'active' : ''}`}
                    style={invLowStockFilter ? { backgroundColor: '#B87B14', borderColor: '#B87B14', color: '#fff' } : {}}
                    onClick={() => { setInvLowStockFilter(!invLowStockFilter); setInvPage(0); }}
                  >
                    ⚠️ Low Stock Only
                  </button>
                </div>
              </div>

              {/* Table */}
              <div className="panel">
                <div className="panel-body no-padding">
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>SKU</th>
                          <th>Product Name</th>
                          <th>Category</th>
                          <th>HSN Code</th>
                          <th className="num-align">GST Rate</th>
                          <th className="num-align">Unit Price</th>
                          <th className="num-align">Stock Qty</th>
                          <th className="num-align">Reorder Level</th>
                          <th>Status</th>
                          <th className="num-align">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {invLoading ? (
                          <tr>
                            <td colSpan="10" style={{ padding: '32px', textAlign: 'center' }}>
                              <div className="skeleton-box" style={{ height: '24px', width: '60%', margin: '0 auto 8px' }} />
                              <div className="skeleton-box" style={{ height: '20px', width: '40%', margin: '0 auto' }} />
                            </td>
                          </tr>
                        ) : inventoryItems.length > 0 ? (
                          inventoryItems.map((item, idx) => {
                            const isOut = item.quantity === 0;
                            const isLow = !isOut && item.quantity <= item.reorder_level;
                            return (
                              <tr key={idx}>
                                <td><span className="sku-badge">{item.sku}</span></td>
                                <td style={{ fontWeight: 600 }}>{item.name}</td>
                                <td>{item.category}</td>
                                <td><code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>{item.hsn_code || '—'}</code></td>
                                <td className="num-align">
                                  <span className="status-tag gst-tag">{item.gst_rate}%</span>
                                </td>
                                <td className="num-align" style={{ fontWeight: 600 }}>
                                  {formatINR(item.unit_price)}
                                </td>
                                <td className="num-align" style={{ fontWeight: 700, color: isOut ? '#B94A48' : isLow ? '#B87B14' : '#35664A' }}>
                                  {item.quantity}
                                </td>
                                <td className="num-align">{item.reorder_level}</td>
                                <td>
                                  <span className={`status-tag ${isOut ? 'out-of-stock' : isLow ? 'low-stock' : 'in-stock'}`}>
                                    {isOut ? 'Out of Stock' : isLow ? 'Low Stock' : 'In Stock'}
                                  </span>
                                </td>
                                <td className="num-align">
                                  <div style={{ display: 'inline-flex', gap: '6px' }}>
                                    <button
                                      className="btn btn-secondary btn-sm"
                                      onClick={() => openEditProduct(item)}
                                      title="Edit product parameters"
                                    >
                                      <Icons.Edit /> Edit
                                    </button>
                                    <button
                                      className="btn btn-secondary btn-sm"
                                      onClick={() => openCalcModal(item)}
                                      title="Calculate Tax"
                                    >
                                      Calc
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            );
                          })
                        ) : (
                          <tr>
                            <td colSpan="10" className="empty-box">
                              No products found matching your filter criteria.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Pagination Bar */}
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 20px', borderTop: '1px solid var(--border-subtle)', background: '#FAF9F5', fontSize: '0.8125rem' }}>
                    <span>Showing {invPage * invPageSize + 1}–{Math.min((invPage + 1) * invPageSize, invTotal)} of {invTotal} records</span>
                    <div style={{ display: 'flex', gap: '8px' }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        disabled={invPage === 0}
                        onClick={() => setInvPage(p => Math.max(0, p - 1))}
                      >
                        Previous
                      </button>
                      <button
                        className="btn btn-secondary btn-sm"
                        disabled={(invPage + 1) * invPageSize >= invTotal}
                        onClick={() => setInvPage(p => p + 1)}
                      >
                        Next
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 3: REORDER MANAGEMENT (WORKFLOW)
             ════════════════════════════════════════════════════ */}
          {currentView === 'reorder' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Reorder &amp; Replenishment Management</h1>
                  <p className="page-subtitle">Transparent replenishment calculations based on supplier lead times, average daily consumption, and safety stock.</p>
                </div>
                <div className="header-action-group">
                  <div className="quick-stats-badge">
                    <span>Estimated Replenishment Cost:</span>
                    <strong>{formatINR(reorderData.total_estimated_replenishment_cost)}</strong>
                  </div>
                  <button className="btn btn-secondary btn-sm" onClick={() => downloadCSV('reorder_recommendations.csv', reorderData.recommendations)}>
                    <Icons.Download /> Export Plan
                  </button>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">
                    <Icons.Reorder />
                    Active Replenishment Recommendations ({reorderData.total_items_to_reorder} items)
                  </span>
                </div>
                <div className="panel-body no-padding">
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Urgency</th>
                          <th>SKU</th>
                          <th>Product Name</th>
                          <th>Supplier &amp; State</th>
                          <th className="num-align">Lead Time</th>
                          <th className="num-align">On Hand</th>
                          <th className="num-align">Threshold</th>
                          <th className="num-align">Suggested Order</th>
                          <th className="num-align">Est. Cost</th>
                          <th className="num-align">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {reorderLoading ? (
                          <tr><td colSpan="10" style={{ padding: '32px', textAlign: 'center' }}>Computing lead times and replenishment quantities...</td></tr>
                        ) : reorderData.recommendations.length > 0 ? (
                          reorderData.recommendations.map((item, idx) => (
                            <tr key={idx}>
                              <td>
                                <span className={`status-tag ${item.urgency === 'CRITICAL' ? 'out-of-stock' : 'low-stock'}`}>
                                  {item.urgency}
                                </span>
                              </td>
                              <td><span className="sku-badge">{item.sku}</span></td>
                              <td>
                                <div style={{ fontWeight: 600 }}>{item.name}</div>
                                <div style={{ fontSize: '0.6875rem', color: '#777A72' }}>{item.rationale}</div>
                              </td>
                              <td>
                                <div>{item.supplier_name}</div>
                                <div style={{ fontSize: '0.6875rem', color: '#777A72' }}>{item.supplier_state}</div>
                              </td>
                              <td className="num-align">{item.lead_time_days} days</td>
                              <td className="num-align" style={{ fontWeight: 700, color: item.current_quantity === 0 ? '#B94A48' : '#B87B14' }}>
                                {item.current_quantity}
                              </td>
                              <td className="num-align">{item.reorder_level}</td>
                              <td className="num-align" style={{ fontWeight: 700, color: '#35664A' }}>
                                {item.suggested_order_qty} units
                              </td>
                              <td className="num-align" style={{ fontWeight: 600 }}>
                                {formatINR(item.estimated_cost)}
                              </td>
                              <td className="num-align">
                                <button
                                  className="btn btn-primary btn-sm"
                                  onClick={() => { setPoModalItem(item); setPoNotes(''); }}
                                >
                                  Approve PO
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr><td colSpan="10" className="empty-box">All inventory levels are currently sufficient.</td></tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 4: GST INTELLIGENCE (ISSUE DESK)
             ════════════════════════════════════════════════════ */}
          {currentView === 'gst_intelligence' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">GST Intelligence &amp; Data Quality Desk</h1>
                  <p className="page-subtitle">Automated inspection of inventory and transaction records against official CBIC notifications and Rule 46 requirements.</p>
                </div>
                <div className="header-action-group">
                  <button className="btn btn-secondary btn-sm" onClick={() => downloadCSV('gst_audit_issues.csv', gstIssuesData.issues)}>
                    <Icons.Download /> Export Audit Report
                  </button>
                  <button className="btn btn-primary btn-sm" onClick={fetchGstIssues}>
                    Run Re-Audit
                  </button>
                </div>
              </div>

              {/* Issues Table */}
              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">
                    <Icons.Shield />
                    Detected GST Discrepancies ({gstIssuesData.total_issues})
                  </span>
                </div>
                <div className="panel-body no-padding">
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Severity</th>
                          <th>SKU</th>
                          <th>Product Name</th>
                          <th>Issue Category</th>
                          <th>Evidence &amp; Rule Citation</th>
                          <th className="num-align">Current</th>
                          <th className="num-align">Expected</th>
                          <th className="num-align">Review</th>
                        </tr>
                      </thead>
                      <tbody>
                        {gstIssuesLoading ? (
                          <tr><td colSpan="8" style={{ padding: '32px', textAlign: 'center' }}>Scanning catalog against GST rate schedules...</td></tr>
                        ) : gstIssuesData.issues.length > 0 ? (
                          gstIssuesData.issues.map((issue, idx) => (
                            <tr key={idx}>
                              <td>
                                <span className={`status-tag ${issue.severity === 'CRITICAL' ? 'out-of-stock' : 'low-stock'}`}>
                                  {issue.severity}
                                </span>
                              </td>
                              <td><span className="sku-badge">{issue.sku}</span></td>
                              <td style={{ fontWeight: 600 }}>{issue.item_name}</td>
                              <td><code style={{ fontSize: '0.75rem' }}>{issue.issue_type}</code></td>
                              <td>
                                <div style={{ fontSize: '0.8125rem' }}>{issue.evidence}</div>
                                <div style={{ fontSize: '0.6875rem', color: '#777A72', fontStyle: 'italic', marginTop: '2px' }}>{issue.source_reference}</div>
                              </td>
                              <td className="num-align">{issue.current_rate}%</td>
                              <td className="num-align" style={{ fontWeight: 700, color: '#35664A' }}>{issue.expected_rate}%</td>
                              <td className="num-align">
                                <button
                                  className="btn btn-secondary btn-sm"
                                  onClick={() => {
                                    setResolveModalIssue(issue);
                                    setCorrectedRate(String(issue.expected_rate));
                                    setResolutionNotes(`Verified mapping for ${issue.item_name} under ${issue.source_reference}`);
                                  }}
                                >
                                  Resolve
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr><td colSpan="8" className="empty-box">No GST compliance discrepancies detected.</td></tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 5: INVOICES & ARITHMETIC VALIDATION
             ════════════════════════════════════════════════════ */}
          {currentView === 'invoices' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Invoices &amp; Arithmetic Validation</h1>
                  <p className="page-subtitle">Verify supplier and sales invoices for mathematical accuracy, intra/inter-state tax split, and HSN rate alignment.</p>
                </div>
                <div className="header-action-group">
                  <button className="btn btn-primary btn-sm" onClick={() => { setInvoiceValidateModalOpen(true); setValidationReport(null); }}>
                    <Icons.Plus /> Test &amp; Validate New Invoice
                  </button>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span className="panel-title">
                    <Icons.FileText />
                    Registered Invoices ({invoicesData.total_invoices})
                  </span>
                </div>
                <div className="panel-body no-padding">
                  <div className="table-responsive">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Invoice No</th>
                          <th>Type</th>
                          <th>Date</th>
                          <th>Party / Supplier</th>
                          <th>GSTIN</th>
                          <th className="num-align">Taxable Base</th>
                          <th className="num-align">Total Tax</th>
                          <th className="num-align">Grand Total</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {invoicesData.invoices && invoicesData.invoices.map((inv, idx) => (
                          <tr key={idx}>
                            <td><strong>{inv.invoice_no}</strong></td>
                            <td><span className="sku-badge">{inv.type}</span></td>
                            <td>{inv.date}</td>
                            <td style={{ fontWeight: 600 }}>{inv.party_name}</td>
                            <td><code style={{ fontSize: '0.75rem' }}>{inv.party_gstin}</code></td>
                            <td className="num-align">{formatINR(inv.taxable_base)}</td>
                            <td className="num-align">{formatINR(inv.total_tax)}</td>
                            <td className="num-align" style={{ fontWeight: 700, color: '#35664A' }}>{formatINR(inv.grand_total)}</td>
                            <td>
                              <span className={`status-tag ${inv.validation_status === 'VERIFIED' ? 'in-stock' : 'out-of-stock'}`}>
                                {inv.validation_status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 6: SUPPLIERS DIRECTORY
             ════════════════════════════════════════════════════ */}
          {currentView === 'suppliers' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Suppliers Directory</h1>
                  <p className="page-subtitle">Registered supplier profiles, states, GSTIN identifiers, fulfillment lead times, and total warehouse supply value.</p>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '16px' }}>
                {suppliersData.suppliers && suppliersData.suppliers.map((s, idx) => (
                  <div key={idx} className="panel" style={{ marginBottom: 0 }}>
                    <div className="panel-header">
                      <span className="panel-title">
                        <Icons.Truck />
                        {s.name}
                      </span>
                      <span className="sku-badge">{s.supplier_id}</span>
                    </div>
                    <div className="panel-body">
                      <div className="breakdown-row">
                        <span style={{ color: '#777A72' }}>State / Jurisdiction</span>
                        <strong>{s.state}</strong>
                      </div>
                      <div className="breakdown-row">
                        <span style={{ color: '#777A72' }}>GSTIN</span>
                        <code>{s.gstin}</code>
                      </div>
                      <div className="breakdown-row">
                        <span style={{ color: '#777A72' }}>Avg. Lead Time</span>
                        <strong>{s.lead_time_days} business days</strong>
                      </div>
                      <div className="breakdown-row">
                        <span style={{ color: '#777A72' }}>Catalog Products</span>
                        <strong>{s.linked_products_count} SKUs</strong>
                      </div>
                      <div className="breakdown-row total-row">
                        <span>Total Warehouse Stock Supplied</span>
                        <span style={{ color: '#35664A' }}>{formatINR(s.total_supplied_value)}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 7: REPORTS & ANALYTICS
             ════════════════════════════════════════════════════ */}
          {currentView === 'reports' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Reports &amp; Analytics</h1>
                  <p className="page-subtitle">Audited inventory valuations, stockout risk distribution, and GST tax liability by slab.</p>
                </div>
                <div className="header-action-group">
                  <button className="btn btn-secondary btn-sm" onClick={() => analyticsData && downloadCSV('category_valuation_report.csv', analyticsData.category_valuation)}>
                    <Icons.Download /> Export Valuation CSV
                  </button>
                  <button className="btn btn-secondary btn-sm" onClick={() => analyticsData && downloadCSV('gst_tax_liability_report.csv', analyticsData.tax_slab_exposure)}>
                    <Icons.Download /> Export Tax Slabs CSV
                  </button>
                </div>
              </div>

              {analyticsData && (
                <>
                  {/* Valuation Table */}
                  <div className="panel">
                    <div className="panel-header">
                      <span className="panel-title">Category Inventory Valuation Breakdown</span>
                    </div>
                    <div className="panel-body no-padding">
                      <div className="table-responsive">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Category</th>
                              <th className="num-align">Products</th>
                              <th className="num-align">Total Units</th>
                              <th className="num-align">Stock Valuation</th>
                              <th className="num-align">% of Total Value</th>
                            </tr>
                          </thead>
                          <tbody>
                            {analyticsData.category_valuation.map((cat, idx) => (
                              <tr key={idx}>
                                <td style={{ fontWeight: 600 }}>{cat.category}</td>
                                <td className="num-align">{cat.items}</td>
                                <td className="num-align">{cat.units}</td>
                                <td className="num-align" style={{ fontWeight: 600 }}>{formatINR(cat.stock_value)}</td>
                                <td className="num-align">{cat.share_percent}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>

                  {/* Tax Slab Exposure */}
                  <div className="panel">
                    <div className="panel-header">
                      <span className="panel-title">GST Tax Exposure by Slab</span>
                    </div>
                    <div className="panel-body no-padding">
                      <div className="table-responsive">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>GST Rate Slab</th>
                              <th className="num-align">Taxable Inventory Base</th>
                              <th className="num-align">Potential Output Tax Liability</th>
                            </tr>
                          </thead>
                          <tbody>
                            {analyticsData.tax_slab_exposure.map((slab, idx) => (
                              <tr key={idx}>
                                <td><span className="status-tag gst-tag">{slab.slab}</span></td>
                                <td className="num-align">{formatINR(slab.inventory_base)}</td>
                                <td className="num-align" style={{ fontWeight: 700, color: '#35664A' }}>{formatINR(slab.potential_tax)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 8: ACTIONABLE ALERTS
             ════════════════════════════════════════════════════ */}
          {currentView === 'alerts' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Actionable Alerts &amp; Notices</h1>
                  <p className="page-subtitle">Immediate operational and compliance triggers generated from live database checks.</p>
                </div>
                <div className="header-action-group">
                  {notifications.length > 0 && (
                    <button className="btn btn-secondary btn-sm" onClick={() => setNotifications([])}>
                      <Icons.Trash /> Clear All
                    </button>
                  )}
                </div>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {/* System Alerts from API */}
                {alertsData.alerts && alertsData.alerts.map((alert, idx) => (
                  <div key={idx} className="panel" style={{ marginBottom: 0, padding: '16px 20px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <span className={`status-tag ${alert.severity === 'CRITICAL' ? 'out-of-stock' : alert.severity === 'WARNING' ? 'low-stock' : 'in-stock'}`}>
                          {alert.severity}
                        </span>
                        <strong style={{ fontSize: '0.9375rem' }}>{alert.title}</strong>
                      </div>
                      <span style={{ fontSize: '0.75rem', color: '#777A72' }}>{alert.timestamp}</span>
                    </div>
                    <p style={{ fontSize: '0.8125rem', color: '#292D29', margin: 0 }}>{alert.message}</p>
                  </div>
                ))}
                {/* Cross-page Activity Notifications */}
                {notifications.map((notif) => (
                  <div key={notif.id} className="panel" style={{ marginBottom: 0, padding: '16px 20px', borderLeft: '4px solid #1a7e5a' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <span className={`status-tag ${notif.severity === 'warning' ? 'low-stock' : notif.severity === 'success' ? 'in-stock' : 'in-stock'}`}>
                          {notif.type.toUpperCase()}
                        </span>
                        <strong style={{ fontSize: '0.9375rem' }}>{notif.title}</strong>
                      </div>
                      <span style={{ fontSize: '0.75rem', color: '#777A72' }}>{new Date(notif.timestamp).toLocaleString()}</span>
                    </div>
                    <p style={{ fontSize: '0.8125rem', color: '#292D29', margin: 0 }}>{notif.message}</p>
                    {notif.sku && (
                      <p style={{ fontSize: '0.75rem', color: '#777A72', marginTop: '6px' }}>
                        <strong>SKU:</strong> {notif.sku} &nbsp;|&nbsp; <strong>Item:</strong> {notif.itemName || '-'}
                      </p>
                    )}
                  </div>
                ))}
                {(alertsData.alerts?.length === 0 && notifications.length === 0) && (
                  <div className="panel" style={{ marginBottom: 0, padding: '24px 20px', textAlign: 'center', color: '#777A72' }}>
                    No alerts or notifications. All clear!
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 9: BUSINESS SETTINGS & PROFILE
             ════════════════════════════════════════════════════ */}
          {currentView === 'settings' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Business Profile &amp; Settings</h1>
                  <p className="page-subtitle">Configure legal entity details, GSTIN registration, threshold alerts, and compliance settings.</p>
                </div>
              </div>

              <div className="panel" style={{ maxWidth: '640px' }}>
                <div className="panel-header">
                  <span className="panel-title">Legal Entity Configuration</span>
                </div>
                <div className="panel-body">
                  <form onSubmit={handleSaveSettings}>
                    <div className="form-group">
                      <label className="form-label">Legal Business Name</label>
                      <input
                        type="text"
                        className="form-control"
                        value={settingsForm.business_name}
                        onChange={e => setSettingsForm({ ...settingsForm, business_name: e.target.value })}
                        required
                      />
                    </div>

                    <div className="grid-2">
                      <div className="form-group">
                        <label className="form-label">GSTIN Identifier</label>
                        <input
                          type="text"
                          className="form-control"
                          value={settingsForm.gstin}
                          onChange={e => setSettingsForm({ ...settingsForm, gstin: e.target.value })}
                          required
                        />
                      </div>
                      <div className="form-group">
                        <label className="form-label">Registered State / Jurisdiction</label>
                        <input
                          type="text"
                          className="form-control"
                          value={settingsForm.state}
                          onChange={e => setSettingsForm({ ...settingsForm, state: e.target.value })}
                          required
                        />
                      </div>
                    </div>

                    <div className="grid-2">
                      <div className="form-group">
                        <label className="form-label">Annual Turnover Bracket</label>
                        <select
                          className="form-control"
                          value={settingsForm.turnover_bracket}
                          onChange={e => setSettingsForm({ ...settingsForm, turnover_bracket: e.target.value })}
                        >
                          <option value="Under 1.5Cr">Under ₹1.5 Crore (2-digit HSN)</option>
                          <option value="1.5Cr - 5Cr">₹1.5 Crore – ₹5 Crore (4-digit HSN mandated)</option>
                          <option value="Above 5Cr">Above ₹5 Crore (6-digit HSN mandated)</option>
                        </select>
                      </div>
                      <div className="form-group">
                        <label className="form-label">Default Supplier Lead Time (Days)</label>
                        <input
                          type="number"
                          className="form-control"
                          value={settingsForm.default_lead_time_days}
                          onChange={e => setSettingsForm({ ...settingsForm, default_lead_time_days: Number(e.target.value) })}
                          min="1"
                        />
                      </div>
                    </div>

                    <div style={{ marginTop: '16px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <button type="submit" className="btn btn-primary">
                        Save Configurations
                      </button>
                      {settingsSaved && (
                        <span style={{ color: '#35664A', fontSize: '0.8125rem', fontWeight: 600 }}>
                          ✓ Settings saved successfully
                        </span>
                      )}
                    </div>
                  </form>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 10: STANDALONE TAX CALCULATOR
             ════════════════════════════════════════════════════ */}
          {currentView === 'calculator' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Deterministic GST Calculator</h1>
                  <p className="page-subtitle">Instant, verifiable tax split calculator adhering to CBIC statutory rounding rules.</p>
                </div>
              </div>

              <div className="panel">
                <div className="panel-body">
                  <div className="calc-grid">
                    <div>
                      <div className="form-group">
                        <label className="form-label">Taxable Base Amount (₹)</label>
                        <input
                          type="number"
                          className="form-control"
                          value={standaloneBase}
                          onChange={e => setStandaloneBase(e.target.value)}
                          placeholder="e.g. 5000"
                        />
                      </div>

                      <div className="form-group">
                        <label className="form-label">Applicable GST Rate (%)</label>
                        <div style={{ display: 'flex', gap: '8px' }}>
                          {[0, 5, 12, 18, 28].map(r => (
                            <button
                              key={r}
                              type="button"
                              className={`btn btn-sm ${standaloneRate === r ? 'btn-primary' : 'btn-secondary'}`}
                              onClick={() => setStandaloneRate(r)}
                            >
                              {r}%
                            </button>
                          ))}
                        </div>
                      </div>

                      <div className="form-group">
                        <label className="form-label">Supply Type</label>
                        <div style={{ display: 'flex', gap: '8px' }}>
                          <button
                            type="button"
                            className={`btn btn-sm ${standaloneIntra ? 'btn-primary' : 'btn-secondary'}`}
                            onClick={() => setStandaloneIntra(true)}
                          >
                            Intra-State (CGST + SGST)
                          </button>
                          <button
                            type="button"
                            className={`btn btn-sm ${!standaloneIntra ? 'btn-primary' : 'btn-secondary'}`}
                            onClick={() => setStandaloneIntra(false)}
                          >
                            Inter-State (IGST)
                          </button>
                        </div>
                      </div>
                    </div>

                    <div>
                      {standaloneResult ? (
                        <div className="tax-breakdown-card">
                          <div className="breakdown-row">
                            <span style={{ color: 'var(--text-secondary)' }}>Taxable Base Amount</span>
                            <span style={{ fontWeight: 600 }}>{formatINR(standaloneResult.base_amount)}</span>
                          </div>

                          <div className="breakdown-row">
                            <span style={{ color: 'var(--text-secondary)' }}>Applicable GST Rate</span>
                            <span className="status-tag gst-tag">{standaloneResult.gst_rate}%</span>
                          </div>

                          {standaloneResult.intra_state ? (
                            <>
                              <div className="breakdown-row">
                                <span style={{ color: 'var(--text-secondary)' }}>CGST ({standaloneResult.cgst_rate}%)</span>
                                <span style={{ fontWeight: 600, color: 'var(--brand-primary)' }}>{formatINR(standaloneResult.cgst_amount)}</span>
                              </div>
                              <div className="breakdown-row">
                                <span style={{ color: 'var(--text-secondary)' }}>SGST ({standaloneResult.sgst_rate}%)</span>
                                <span style={{ fontWeight: 600, color: 'var(--brand-primary)' }}>{formatINR(standaloneResult.sgst_amount)}</span>
                              </div>
                            </>
                          ) : (
                            <div className="breakdown-row">
                              <span style={{ color: 'var(--text-secondary)' }}>IGST ({standaloneResult.igst_rate}%)</span>
                              <span style={{ fontWeight: 600, color: 'var(--brand-primary)' }}>{formatINR(standaloneResult.igst_amount)}</span>
                            </div>
                          )}

                          <div className="breakdown-row" style={{ backgroundColor: '#FAF9F5', padding: '8px 10px', borderRadius: '4px' }}>
                            <span style={{ fontWeight: 600 }}>Total Tax Amount</span>
                            <span style={{ fontWeight: 700, color: 'var(--brand-primary)' }}>{formatINR(standaloneResult.total_tax)}</span>
                          </div>

                          <div className="breakdown-row total-row">
                            <span>Grand Total (Invoice Value)</span>
                            <span style={{ color: '#35664A', fontSize: '1.25rem' }}>{formatINR(standaloneResult.grand_total)}</span>
                          </div>

                          <div style={{ marginTop: '14px', fontSize: '0.6875rem', color: '#777A72', fontStyle: 'italic' }}>
                            {standaloneResult.summary}
                          </div>
                        </div>
                      ) : (
                        <div className="empty-box">Enter a base amount to see the tax split.</div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 11: OFFICIAL GST DOCUMENTS
             ════════════════════════════════════════════════════ */}
          {currentView === 'documents' && (
            <div>
              <div className="page-header-block">
                <div>
                  <h1 className="page-title">Verified GST Knowledge Base</h1>
                  <p className="page-subtitle">Official CBIC rate notifications, Council recommendations, and sectoral booklets used for RAG grounding.</p>
                </div>
                <div className="header-action-group">
                  <span className="status-tag in-stock">
                    1,983 Embedded Passages Indexed
                  </span>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '16px' }}>
                {documents && documents.length > 0 ? (
                  documents.map((doc, i) => (
                    <div key={i} className="panel" style={{ marginBottom: 0 }}>
                      <div className="panel-header">
                        <span className="panel-title" style={{ fontSize: '0.875rem' }}>
                          <Icons.Documents />
                          {doc.title}
                        </span>
                      </div>
                      <div className="panel-body" style={{ fontSize: '0.8125rem' }}>
                        <div style={{ marginBottom: '8px', color: '#777A72' }}>
                          <strong>Source File:</strong> <code style={{ fontFamily: 'var(--font-mono)' }}>{doc.file}</code>
                        </div>
                        {doc.context_note && (
                          <div style={{ backgroundColor: '#F4E4BD', border: '1px solid #E5CCA0', padding: '8px 10px', borderRadius: '4px', color: '#6E4907', marginBottom: '10px', fontSize: '0.75rem' }}>
                            <strong>Rule Note:</strong> {doc.context_note}
                          </div>
                        )}
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '14px' }}>
                          <span style={{ fontSize: '0.6875rem', color: '#777A72' }}>Accessed: {doc.accessed || '2026-10'}</span>
                          {doc.source_url && (
                            <a
                              href={doc.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="btn btn-outline btn-sm"
                            >
                              Verify on CBIC <Icons.ExternalLink />
                            </a>
                          )}
                        </div>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="empty-box">No document metadata loaded.</div>
                )}
              </div>
            </div>
          )}

          {/* ════════════════════════════════════════════════════
             VIEW 12: AI INVENTORY & GST ASSISTANT
             ════════════════════════════════════════════════════ */}
          {currentView === 'assistant' && (
            <div className="chat-container-card">
              <div className="panel-header" style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Icons.Assistant />
                  <span style={{ fontWeight: 600, fontSize: '0.9375rem' }}>Grounded Business Assistant</span>
                  <span className="status-tag in-stock" style={{ marginLeft: '8px' }}>Atlas + RAG Grounded</span>
                </div>
                {messages.length > 0 && (
                  <button className="btn btn-secondary btn-sm" onClick={handleClearSession}>
                    <Icons.Trash /> Clear Chat
                  </button>
                )}
              </div>

              <div className="chat-viewport">
                {messages.length === 0 ? (
                  <div className="empty-box" style={{ margin: 'auto 0' }}>
                    <div className="empty-icon-wrap"><Icons.Assistant /></div>
                    <div className="empty-heading">How can I assist your business today?</div>
                    <p className="empty-paragraph">
                      Ask about low-stock alerts, category valuations, HSN codes, or rule compliance grounded directly in your inventory database.
                    </p>

                    <div className="suggestions-grid">
                      {examples.map((ex, i) => (
                        <button
                          key={i}
                          id={`example-query-${i}`}
                          className="suggestion-card"
                          onClick={() => handleSendMessage(ex)}
                        >
                          <span>{ex}</span>
                          <span style={{ color: 'var(--brand-primary)' }}>→</span>
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  messages.map((m, idx) => {
                    const isUser = m.role === 'user';
                    return (
                      <div key={idx} className={`msg-row ${isUser ? 'user' : 'bot'}`}>
                        <div className={`avatar-badge ${isUser ? 'user' : 'bot'}`}>
                          {isUser ? 'U' : 'AI'}
                        </div>
                        <div className="msg-body">
                          {m.tools_used && m.tools_used.length > 0 && (
                            <div className="tools-applied-bar">
                              {m.tools_used.map((toolName, tIdx) => (
                                <span
                                  key={tIdx}
                                  className={`tool-chip ${
                                    toolName.includes('gst_rules')
                                      ? 'rag'
                                      : toolName.includes('calc')
                                      ? 'calc'
                                      : 'inv'
                                  }`}
                                >
                                  ⚡ {toolName}
                                </span>
                              ))}
                              {m.latency_ms && (
                                <span style={{ fontSize: '0.6875rem', color: '#777A72', marginLeft: 'auto' }}>
                                  {m.latency_ms}ms
                                </span>
                              )}
                            </div>
                          )}

                          <div className="msg-card">
                            {renderSimpleMarkdown(m.content)}
                          </div>

                          {m.citations && m.citations.length > 0 && (
                            <div className="citation-box">
                              <button
                                className="citation-header-btn"
                                onClick={() =>
                                  setExpandedCitations(prev => ({
                                    ...prev,
                                    [idx]: !prev[idx],
                                  }))
                                }
                              >
                                <span style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <Icons.Documents />
                                  Verified Government Citations ({m.citations.length})
                                </span>
                                <span>{expandedCitations[idx] ? '▲ Hide' : '▼ View'}</span>
                              </button>

                              {expandedCitations[idx] && (
                                <div className="citation-content-list">
                                  {m.citations.map((c, cIdx) => (
                                    <div key={cIdx} className="single-citation">
                                      <div className="citation-doc-name">
                                        {c.doc_title} {c.page ? `· Page ${c.page}` : ''}
                                      </div>
                                      <div className="citation-excerpt">"{c.excerpt}"</div>
                                      {c.url && (
                                        <a
                                          href={c.url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="citation-external-link"
                                        >
                                          Official CBIC Document <Icons.ExternalLink />
                                        </a>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
                {chatLoading && (
                  <div className="msg-row bot">
                    <div className="avatar-badge bot">AI</div>
                    <div className="msg-body">
                      <div className="msg-card" style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#777A72' }}>
                        <span>Consulting verified database &amp; GST documents...</span>
                      </div>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              {/* Chat Footer */}
              <div className="chat-footer">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendMessage();
                  }}
                  className="chat-input-row"
                >
                  <textarea
                    id="chat-textarea-input"
                    className="chat-textarea"
                    rows="1"
                    placeholder="Ask about inventory, GST rates, HSN codes, or rule compliance..."
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        handleSendMessage();
                      }
                    }}
                  />
                  <button
                    type="submit"
                    id="chat-send-btn"
                    className="btn btn-primary"
                    disabled={!chatInput.trim() || chatLoading}
                  >
                    <Icons.Send />
                  </button>
                </form>
                <div className="disclaimer-text">
                  <span>General business assistance only. Cross-verify rates with official CBIC notifications.</span>
                  <span>Session: <code>{sessionId.slice(0, 14)}...</code></span>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* ══════════════════════════════════════════════════════════
         MODAL 1: ADD / EDIT PRODUCT MODAL
         ══════════════════════════════════════════════════════════ */}
      {productModalOpen && (
        <div className="modal-overlay">
          <div className="modal-box modal-lg">
            <div className="modal-header-row">
              <span style={{ fontWeight: 700, fontSize: '1rem' }}>
                {productModalMode === 'create' ? 'Add New Product to Inventory' : `Edit Product (${productForm.sku})`}
              </span>
              <button className="modal-close-btn" onClick={() => setProductModalOpen(false)}>×</button>
            </div>
            <form onSubmit={handleSaveProduct}>
              <div className="modal-content-area">
                <div className="grid-2">
                  <div className="form-group">
                    <label className="form-label">SKU Identifier</label>
                    <input
                      type="text"
                      className="form-control"
                      value={productForm.sku}
                      onChange={e => setProductForm({ ...productForm, sku: e.target.value })}
                      disabled={productModalMode === 'edit'}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Product Name</label>
                    <input
                      type="text"
                      className="form-control"
                      value={productForm.name}
                      onChange={e => setProductForm({ ...productForm, name: e.target.value })}
                      required
                    />
                  </div>
                </div>

                <div className="grid-2">
                  <div className="form-group">
                    <label className="form-label">Category</label>
                    <select
                      className="form-control"
                      value={productForm.category}
                      onChange={e => setProductForm({ ...productForm, category: e.target.value })}
                    >
                      {['Electronics', 'Grocery', 'Stationery', 'Home & Kitchen', 'Personal Care', 'Hardware', 'Clothing', 'Health'].map(c => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">HSN Code (4+ digits)</label>
                    <input
                      type="text"
                      className="form-control"
                      value={productForm.hsn_code}
                      onChange={e => setProductForm({ ...productForm, hsn_code: e.target.value })}
                      required
                    />
                  </div>
                </div>

                <div className="grid-2">
                  <div className="form-group">
                    <label className="form-label">GST Tax Rate (%)</label>
                    <select
                      className="form-control"
                      value={productForm.gst_rate}
                      onChange={e => setProductForm({ ...productForm, gst_rate: Number(e.target.value) })}
                    >
                      {[0, 5, 12, 18, 28].map(r => (
                        <option key={r} value={r}>{r}%</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Unit Price (₹)</label>
                    <input
                      type="number"
                      step="0.01"
                      className="form-control"
                      value={productForm.unit_price}
                      onChange={e => setProductForm({ ...productForm, unit_price: Number(e.target.value) })}
                      min="0.01"
                      required
                    />
                  </div>
                </div>

                <div className="grid-2">
                  <div className="form-group">
                    <label className="form-label">Stock Quantity</label>
                    <input
                      type="number"
                      className="form-control"
                      value={productForm.quantity}
                      onChange={e => setProductForm({ ...productForm, quantity: Number(e.target.value) })}
                      min="0"
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Reorder Level</label>
                    <input
                      type="number"
                      className="form-control"
                      value={productForm.reorder_level}
                      onChange={e => setProductForm({ ...productForm, reorder_level: Number(e.target.value) })}
                      min="1"
                      required
                    />
                  </div>
                </div>
              </div>

              <div className="modal-actions">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setProductModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  {productModalMode === 'create' ? 'Save Product' : 'Update Product'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════
         MODAL 2: APPROVE REORDER PURCHASE ORDER MODAL
         ══════════════════════════════════════════════════════════ */}
      {poModalItem && (
        <div className="modal-overlay">
          <div className="modal-box">
            <div className="modal-header-row">
              <span style={{ fontWeight: 700 }}>Confirm Replenishment Order</span>
              <button className="modal-close-btn" onClick={() => setPoModalItem(null)}>×</button>
            </div>
            <div className="modal-content-area">
              <p style={{ fontSize: '0.8125rem', marginBottom: '14px' }}>
                Review and approve replenishment for <strong>{poModalItem.name}</strong> ({poModalItem.sku}):
              </p>
              <div className="tax-breakdown-card" style={{ marginBottom: '16px' }}>
                <div className="breakdown-row">
                  <span>Supplier</span>
                  <strong>{poModalItem.supplier_name} ({poModalItem.supplier_state})</strong>
                </div>
                <div className="breakdown-row">
                  <span>Lead Time</span>
                  <strong>{poModalItem.lead_time_days} business days</strong>
                </div>
                <div className="breakdown-row">
                  <span>Suggested Replenishment Qty</span>
                  <strong style={{ color: '#35664A' }}>{poModalItem.suggested_order_qty} units</strong>
                </div>
                <div className="breakdown-row total-row">
                  <span>Estimated Total PO Value</span>
                  <span style={{ color: '#35664A' }}>{formatINR(poModalItem.estimated_cost)}</span>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Order Notes / Instructions</label>
                <textarea
                  className="form-control"
                  rows="2"
                  value={poNotes}
                  onChange={e => setPoNotes(e.target.value)}
                  placeholder="e.g. Expedited delivery requested by store manager."
                />
              </div>
            </div>
            <div className="modal-actions">
              <button className="btn btn-secondary btn-sm" onClick={() => setPoModalItem(null)}>
                Cancel
              </button>
              <button className="btn btn-primary btn-sm" onClick={handleApprovePO}>
                Approve &amp; Issue Purchase Order
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════
         MODAL 3: RESOLVE GST ISSUE MODAL
         ══════════════════════════════════════════════════════════ */}
      {resolveModalIssue && (
        <div className="modal-overlay">
          <div className="modal-box">
            <div className="modal-header-row">
              <span style={{ fontWeight: 700 }}>Resolve GST Classification Issue</span>
              <button className="modal-close-btn" onClick={() => setResolveModalIssue(null)}>×</button>
            </div>
            <div className="modal-content-area">
              <div style={{ marginBottom: '14px', fontSize: '0.8125rem' }}>
                <strong>Product:</strong> {resolveModalIssue.item_name} (<code>{resolveModalIssue.sku}</code>)
              </div>
              <div className="tax-breakdown-card" style={{ marginBottom: '16px' }}>
                <div className="breakdown-row">
                  <span>Issue Type</span>
                  <code style={{ color: '#B94A48' }}>{resolveModalIssue.issue_type}</code>
                </div>
                <div className="breakdown-row">
                  <span>Current GST Rate</span>
                  <strong>{resolveModalIssue.current_rate}%</strong>
                </div>
                <div className="breakdown-row">
                  <span>Statutory Target Rate</span>
                  <strong style={{ color: '#35664A' }}>{resolveModalIssue.expected_rate}%</strong>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Corrected GST Rate (%)</label>
                <select
                  className="form-control"
                  value={correctedRate}
                  onChange={e => setCorrectedRate(e.target.value)}
                >
                  {[0, 5, 12, 18, 28].map(r => (
                    <option key={r} value={r}>{r}%</option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Reviewer Audit Justification Note</label>
                <textarea
                  className="form-control"
                  rows="2"
                  value={resolutionNotes}
                  onChange={e => setResolutionNotes(e.target.value)}
                  required
                />
              </div>
            </div>
            <div className="modal-actions">
              <button className="btn btn-secondary btn-sm" onClick={() => setResolveModalIssue(null)}>
                Cancel
              </button>
              <button className="btn btn-primary btn-sm" onClick={handleResolveIssue}>
                Save Resolution &amp; Update Item
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════
         MODAL 4: INVOICE VALIDATION TEST MODAL
         ══════════════════════════════════════════════════════════ */}
      {invoiceValidateModalOpen && (
        <div className="modal-overlay">
          <div className="modal-box modal-lg">
            <div className="modal-header-row">
              <span style={{ fontWeight: 700 }}>Validate Business Invoice</span>
              <button className="modal-close-btn" onClick={() => setInvoiceValidateModalOpen(false)}>×</button>
            </div>
            <div className="modal-content-area">
              <div className="grid-2">
                <div className="form-group">
                  <label className="form-label">Invoice Number</label>
                  <input
                    type="text"
                    className="form-control"
                    value={testInvoicePayload.invoice_no}
                    onChange={e => setTestInvoicePayload({ ...testInvoicePayload, invoice_no: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Counterparty GSTIN</label>
                  <input
                    type="text"
                    className="form-control"
                    value={testInvoicePayload.party_gstin}
                    onChange={e => setTestInvoicePayload({ ...testInvoicePayload, party_gstin: e.target.value })}
                  />
                </div>
              </div>

              <div className="grid-2">
                <div className="form-group">
                  <label className="form-label">Declared Taxable Base (₹)</label>
                  <input
                    type="number"
                    className="form-control"
                    value={testInvoicePayload.declared_taxable_base}
                    onChange={e => setTestInvoicePayload({ ...testInvoicePayload, declared_taxable_base: Number(e.target.value) })}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Declared Total Tax (₹)</label>
                  <input
                    type="number"
                    className="form-control"
                    value={testInvoicePayload.declared_total_tax}
                    onChange={e => setTestInvoicePayload({ ...testInvoicePayload, declared_total_tax: Number(e.target.value) })}
                  />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Declared Invoice Grand Total (₹)</label>
                <input
                  type="number"
                  className="form-control"
                  value={testInvoicePayload.declared_grand_total}
                  onChange={e => setTestInvoicePayload({ ...testInvoicePayload, declared_grand_total: Number(e.target.value) })}
                />
              </div>

              <button className="btn btn-primary btn-sm" onClick={handleRunInvoiceValidation} style={{ marginBottom: '14px' }}>
                Run Deterministic Arithmetic &amp; Catalog Check
              </button>

              {validationReport && (
                <div className="tax-breakdown-card">
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                    <strong>Validation Verdict:</strong>
                    <span className={`status-tag ${validationReport.is_valid ? 'in-stock' : 'out-of-stock'}`}>
                      {validationReport.status}
                    </span>
                  </div>

                  {validationReport.checks_passed && validationReport.checks_passed.map((chk, i) => (
                    <div key={i} style={{ fontSize: '0.75rem', color: '#1C4427', marginTop: '3px' }}>
                      ✓ {chk}
                    </div>
                  ))}

                  {validationReport.discrepancies && validationReport.discrepancies.map((disc, i) => (
                    <div key={i} style={{ fontSize: '0.75rem', color: '#B94A48', marginTop: '3px', fontWeight: 600 }}>
                      ⚠ {disc}
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="modal-actions">
              <button className="btn btn-secondary btn-sm" onClick={() => setInvoiceValidateModalOpen(false)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════
         MODAL 5: QUICK GST CALC MODAL (FROM ROW)
         ══════════════════════════════════════════════════════════ */}
      {calcModalItem && (
        <div className="modal-overlay">
          <div className="modal-box">
            <div className="modal-header-row">
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.9375rem' }}>Quick Tax Calculator</div>
                <span style={{ fontSize: '0.75rem', color: '#777A72' }}>{calcModalItem.name} ({calcModalItem.sku})</span>
              </div>
              <button className="modal-close-btn" onClick={() => setCalcModalItem(null)}>×</button>
            </div>

            <div className="modal-content-area">
              <div className="form-group">
                <label className="form-label">Selling Quantity (Units)</label>
                <input
                  type="number"
                  min="1"
                  max={calcModalItem.quantity || 1000}
                  className="form-control"
                  value={calcModalQty}
                  onChange={(e) => {
                    const q = Math.max(1, parseInt(e.target.value) || 1);
                    setCalcModalQty(q);
                    runModalCalc(calcModalItem, q, calcModalIntra);
                  }}
                />
                {calcModalQty > calcModalItem.quantity && (
                  <div style={{ color: '#B94A48', fontSize: '0.75rem', marginTop: '2px' }}>
                    Note: Requested quantity exceeds on-hand stock ({calcModalItem.quantity} units).
                  </div>
                )}
              </div>

              <div className="form-group">
                <label className="form-label">Supply Type</label>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button
                    type="button"
                    className={`btn btn-sm ${calcModalIntra ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => {
                      setCalcModalIntra(true);
                      runModalCalc(calcModalItem, calcModalQty, true);
                    }}
                  >
                    Intra-State (CGST + SGST)
                  </button>
                  <button
                    type="button"
                    className={`btn btn-sm ${!calcModalIntra ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => {
                      setCalcModalIntra(false);
                      runModalCalc(calcModalItem, calcModalQty, false);
                    }}
                  >
                    Inter-State (IGST)
                  </button>
                </div>
              </div>

              {calcModalResult && (
                <div className="tax-breakdown-card" style={{ padding: '12px 14px' }}>
                  <div className="breakdown-row">
                    <span>Base Value ({calcModalQty} × {formatINR(calcModalItem.unit_price)})</span>
                    <span>{formatINR(calcModalResult.base_amount)}</span>
                  </div>
                  <div className="breakdown-row">
                    <span>GST ({calcModalResult.gst_rate}%)</span>
                    <span>{formatINR(calcModalResult.total_tax)}</span>
                  </div>
                  <div className="breakdown-row total-row">
                    <span>Total Amount</span>
                    <span style={{ color: '#35664A' }}>{formatINR(calcModalResult.grand_total)}</span>
                  </div>
                </div>
              )}
            </div>

            <div className="modal-actions">
              <button className="btn btn-secondary btn-sm" onClick={() => setCalcModalItem(null)}>
                Close
              </button>
              <button
                className="btn btn-primary btn-sm"
                onClick={() => {
                  setCurrentView('assistant');
                  setCalcModalItem(null);
                  handleSendMessage(`If I sell ${calcModalQty} units of ${calcModalItem.name}, what is the total GST and invoice amount?`);
                }}
              >
                Ask Assistant About This Sale
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
