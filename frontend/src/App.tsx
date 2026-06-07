import React, { useState, useEffect } from "react";

// API endpoints configuration
const API_BASE_URL = "http://localhost:8000/api";

// Helper: Custom SQL Syntax Highlighting
const highlightSQL = (sql: string) => {
  if (!sql) return "";
  
  // Basic SQL keywords
  const keywords = [
    "SELECT", "FROM", "WHERE", "JOIN", "ON", "GROUP BY", "ORDER BY", "LIMIT",
    "LEFT", "RIGHT", "INNER", "OUTER", "CROSS", "AS", "AND", "OR", "IN",
    "WITH", "HAVING", "COUNT", "SUM", "AVG", "MIN", "MAX", "DESC", "ASC"
  ];
  
  let formatted = sql;
  
  // Escape HTML first
  formatted = formatted
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Regex replacement for strings
  formatted = formatted.replace(/('([^'\\]|\\.)*')/g, '<span class="sql-string">$1</span>');

  // Regex replacement for keywords (avoid matching inside HTML tags)
  keywords.forEach((keyword) => {
    const regex = new RegExp(`\\b${keyword}\\b`, "gi");
    formatted = formatted.replace(
      regex,
      (match) => `<span class="sql-keyword">${match.toUpperCase()}</span>`
    );
  });

  // Highlight numbers
  formatted = formatted.replace(/\b(\d+)\b/g, '<span class="sql-number">$1</span>');
  
  // Highlight functions
  formatted = formatted.replace(/\b(COUNT|SUM|AVG|MIN|MAX)\b/g, '<span class="sql-function">$1</span>');

  return formatted;
};

// Helper: CSV Exporter
const exportToCSV = (filename: string, columns: string[], rows: any[]) => {
  if (!rows || !rows.length) return;
  
  const headers = columns.join(",");
  const csvRows = rows.map(row => 
    columns.map(col => {
      const val = row[col];
      const escaped = ("" + (val !== null ? val : "")).replace(/"/g, '""');
      return `"${escaped}"`;
    }).join(",")
  );
  
  const csvContent = "data:text/csv;charset=utf-8," + [headers, ...csvRows].join("\n");
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
};

export default function App() {
  // 1. Theme Configuration
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    const saved = localStorage.getItem("qm_theme");
    return (saved as "dark" | "light") || "dark";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("qm_theme", theme);
  }, [theme]);

  // 2. Session State
  const [token, setToken] = useState<string | null>(localStorage.getItem("qm_token"));
  const [username, setUsername] = useState<string>("");
  const [authView, setAuthView] = useState<"login" | "register">("login");
  const [usernameInput, setUsernameInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  // 3. Active View & Database Context
  const [activeTab, setActiveTab] = useState<"query" | "history" | "schema" | "analytics">("query");
  const [databases, setDatabases] = useState<any[]>([]);
  const [activeDb, setActiveDb] = useState<any | null>(null);
  const [activeSchema, setActiveSchema] = useState<any[]>([]);
  const [schemaLoading, setSchemaLoading] = useState(false);
  const [dbLoading, setDbLoading] = useState(false);

  // 4. Query Workspace State
  const [question, setQuestion] = useState("");
  const [provider, setProvider] = useState("mock");
  const [queryLoading, setQueryLoading] = useState(false);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [queryResult, setQueryResult] = useState<any | null>(null);
  
  // Accordion Expand/Collapse map
  const [expandedCards, setExpandedCards] = useState<Record<string, boolean>>({
    sql: false,
    explanation: true,
    metadata: true,
    schema: false
  });

  const toggleAccordion = (key: string) => {
    setExpandedCards(prev => ({ ...prev, [key]: !prev[key] }));
  };

  // Sorting columns
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" } | null>(null);

  // Pagination results table
  const [currentPage, setCurrentPage] = useState(1);
  const rowsPerPage = 10;

  // 5. History State
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  // 6. Analytics State
  const [analyticsData, setAnalyticsData] = useState<any | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);

  // 7. Database Register Form State
  const [showRegisterDbModal, setShowRegisterDbModal] = useState(false);
  const [newDbName, setNewDbName] = useState("");
  const [newDbPath, setNewDbPath] = useState("");

  // 8. Schema Preview Table State
  const [previewTableData, setPreviewTableData] = useState<any | null>(null);
  const [selectedPreviewTable, setSelectedPreviewTable] = useState<string | null>(null);

  // --- API Request Helpers ---
  const fetchWithAuth = async (endpoint: string, options: RequestInit = {}) => {
    const headers = {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`
    };
    const res = await fetch(`${API_BASE_URL}${endpoint}`, { ...options, headers });
    if (res.status === 401) {
      handleLogout();
      throw new Error("Session expired. Please log in again.");
    }
    return res;
  };

  useEffect(() => {
    if (token) {
      fetchCurrentUser();
      fetchDatabases();
    }
  }, [token]);

  useEffect(() => {
    if (token && activeTab === "history") {
      fetchQueryHistory();
    } else if (token && activeTab === "analytics") {
      fetchAnalyticsSummary();
    } else if (token && activeTab === "schema" && activeDb) {
      fetchActiveSchema();
    }
  }, [activeTab, activeDb]);

  const fetchCurrentUser = async () => {
    try {
      const res = await fetchWithAuth("/auth/me");
      if (res.ok) {
        const data = await res.json();
        setUsername(data.username);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const fetchDatabases = async () => {
    setDbLoading(true);
    try {
      const res = await fetchWithAuth("/databases/");
      if (res.ok) {
        const data = await res.json();
        setDatabases(data);
        
        // Auto-select demo DB if available
        if (data.length > 0 && !activeDb) {
          const demoDb = data.find((d: any) => d.name === "E-Commerce Demo") || data[0];
          selectDatabase(demoDb.id);
        }
      }
    } catch (e) {
      console.error(e);
    } finally {
      setDbLoading(false);
    }
  };

  const selectDatabase = async (dbId: number) => {
    setDbLoading(true);
    try {
      const res = await fetchWithAuth(`/databases/select/${dbId}`, { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        setActiveDb(data);
        fetchActiveSchema();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setDbLoading(false);
    }
  };

  const fetchActiveSchema = async () => {
    setSchemaLoading(true);
    try {
      const res = await fetchWithAuth("/schema/");
      if (res.ok) {
        const data = await res.json();
        setActiveSchema(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setSchemaLoading(false);
    }
  };

  const fetchQueryHistory = async () => {
    setHistoryLoading(true);
    try {
      const res = await fetchWithAuth("/analytics/history");
      if (res.ok) {
        const data = await res.json();
        setHistoryList(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setHistoryLoading(false);
    }
  };

  const fetchAnalyticsSummary = async () => {
    setAnalyticsLoading(true);
    try {
      const res = await fetchWithAuth("/analytics/summary");
      if (res.ok) {
        const data = await res.json();
        setAnalyticsData(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setAnalyticsLoading(false);
    }
  };

  // --- Actions ---
  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    setAuthLoading(true);
    
    try {
      if (authView === "register") {
        const res = await fetch(`${API_BASE_URL}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: usernameInput, password: passwordInput })
        });
        
        const data = await res.json();
        if (!res.ok) {
          const errorMsg = typeof data.detail === "object" ? JSON.stringify(data.detail) : data.detail;
          throw new Error(errorMsg || "Registration failed");
        }
        
        setAuthView("login");
        setAuthError("Registration successful! Please login.");
      } else {
        const formDetails = new URLSearchParams();
        formDetails.append("username", usernameInput);
        formDetails.append("password", passwordInput);
        
        const res = await fetch(`${API_BASE_URL}/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: formDetails
        });
        
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Login failed");
        
        localStorage.setItem("qm_token", data.access_token);
        setToken(data.access_token);
        setUsernameInput("");
        setPasswordInput("");
      }
    } catch (err: any) {
      setAuthError(err.message);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("qm_token");
    setToken(null);
    setUsername("");
    setActiveDb(null);
    setActiveSchema([]);
    setQueryResult(null);
    setHistoryList([]);
    setAnalyticsData(null);
  };

  const handleRegisterDb = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetchWithAuth("/databases/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newDbName,
          connection_type: "sqlite",
          connection_params: { db_path: newDbPath }
        })
      });
      if (res.ok) {
        const data = await res.json();
        setDatabases([...databases, data]);
        setShowRegisterDbModal(false);
        setNewDbName("");
        setNewDbPath("");
        selectDatabase(data.id);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleAskQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;

    setQueryLoading(true);
    setQueryError(null);
    setQueryResult(null);
    setCurrentPage(1);
    setSortConfig(null);

    try {
      const res = await fetchWithAuth("/query/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          provider: provider === "mock" ? "mock" : "openai"
        })
      });

      const data = await res.json();
      if (!res.ok) {
        setQueryError(data.detail?.message || data.detail || "Failed to process query.");
        if (data.detail?.sql) {
          setQueryResult({
            generated_sql: data.detail.sql,
            explanation: "Query violated read-only or complexity rules.",
            success: false,
            columns: [],
            rows: [],
            plan: null
          });
        }
      } else {
        setQueryResult(data);
      }
    } catch (err: any) {
      setQueryError(err.message);
    } finally {
      setQueryLoading(false);
    }
  };

  const handleRerunQuery = (histItem: any) => {
    setQuestion(histItem.question);
    setActiveTab("query");
    setQueryResult({
      generated_sql: histItem.generated_sql,
      explanation: histItem.explanation,
      execution_time_ms: histItem.execution_time_ms,
      cache_hit: histItem.cache_hit,
      rows_returned: histItem.rows_returned,
      success: histItem.success,
      columns: [],
      rows: [],
      plan: {
        tables: histItem.planner_tables,
        joins: histItem.planner_joins,
        estimated_complexity: histItem.planner_complexity,
        limit_applied: histItem.planner_limit_applied,
        modified_sql: histItem.generated_sql
      }
    });
    
    executeRawSQL(histItem.generated_sql);
  };

  const executeRawSQL = async (sql: string) => {
    setQueryLoading(true);
    try {
      const res = await fetchWithAuth("/query/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sql })
      });
      const data = await res.json();
      if (res.ok) {
        setQueryResult((prev: any) => ({
          ...prev,
          columns: data.columns,
          rows: data.rows,
          rows_returned: data.row_count,
          execution_time_ms: data.execution_time_ms,
          success: true
        }));
      } else {
        setQueryError(data.detail?.message || data.detail || "Execution failed.");
      }
    } catch (e: any) {
      setQueryError(e.message);
    } finally {
      setQueryLoading(false);
    }
  };

  const previewTableDataAction = async (tableName: string) => {
    setSelectedPreviewTable(tableName);
    setPreviewTableData(null);
    try {
      const res = await fetchWithAuth(`/schema/preview/${tableName}`);
      if (res.ok) {
        const data = await res.json();
        setPreviewTableData(data);
      }
    } catch (e) {
      console.error(e);
    }
  };

  // --- Sorting column handler ---
  const handleSort = (columnKey: string) => {
    let direction: "asc" | "desc" = "asc";
    if (sortConfig && sortConfig.key === columnKey && sortConfig.direction === "asc") {
      direction = "desc";
    }
    setSortConfig({ key: columnKey, direction });
  };

  const getSortedRows = () => {
    const rows = queryResult?.rows || [];
    if (!sortConfig) return rows;
    return [...rows].sort((a, b) => {
      const aVal = a[sortConfig.key];
      const bVal = b[sortConfig.key];
      if (aVal === null || aVal === undefined) return 1;
      if (bVal === null || bVal === undefined) return -1;
      if (typeof aVal === "number" && typeof bVal === "number") {
        return sortConfig.direction === "asc" ? aVal - bVal : bVal - aVal;
      }
      return sortConfig.direction === "asc"
        ? String(aVal).localeCompare(String(bVal))
        : String(bVal).localeCompare(String(aVal));
    });
  };

  // --- Pagination calculations ---
  const sortedRows = getSortedRows();
  const indexOfLastRow = currentPage * rowsPerPage;
  const indexOfFirstRow = indexOfLastRow - rowsPerPage;
  const currentRows = sortedRows.slice(indexOfFirstRow, indexOfLastRow);
  const totalPages = Math.ceil(sortedRows.length / rowsPerPage);

  // --- Auth Render View ---
  if (!token) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "100vh", padding: "20px", background: "var(--bg-primary)" }}>
        {/* Decorative backdrop glow elements */}
        <div style={{ position: "absolute", top: "10%", left: "15%", width: "250px", height: "250px", borderRadius: "50%", background: "var(--accent-violet)", filter: "blur(120px)", opacity: "0.15", pointerEvents: "none" }}></div>
        <div style={{ position: "absolute", bottom: "10%", right: "15%", width: "300px", height: "300px", borderRadius: "50%", background: "var(--accent-emerald)", filter: "blur(140px)", opacity: "0.12", pointerEvents: "none" }}></div>

        <div className="glass-panel fade-in" style={{ width: "100%", maxWidth: "440px", padding: "40px", position: "relative", zIndex: 1 }}>
          <div style={{ textAlign: "center", marginBottom: "32px" }}>
            <div style={{ display: "inline-flex", background: "var(--accent-gradient)", padding: "14px", borderRadius: "18px", marginBottom: "16px", boxShadow: "0 0 25px rgba(124,58,237,0.3)" }}>
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 2a10 10 0 0 1 7.54 16.59l-1.42-1.42A8 8 0 1 0 12 20v2a10 10 0 0 1-10-10C2 6.48 6.48 2 12 2z"></path>
                <path d="M12 6a6 6 0 1 1-6 6 6 6 0 0 1 6-6zm0 2a4 4 0 1 0 4 4 4 4 0 0 0-4-4z"></path>
              </svg>
            </div>
            <h1 style={{ fontSize: "2.2rem", fontWeight: "800", background: "var(--accent-gradient)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent", letterSpacing: "-0.5px" }}>QueryMind</h1>
            <p style={{ color: "var(--color-text-secondary)", marginTop: "8px", fontSize: "0.9rem", fontWeight: "500" }}>Safe Natural Language to SQL Analytics</p>
          </div>

          <form onSubmit={handleAuth} style={{ display: "flex", flexDirection: "column", gap: "22px" }}>
            {authError && (
              <div style={{ 
                background: authError.includes("success") || authError.includes("successful") ? "rgba(16,185,129,0.08)" : "rgba(225,29,72,0.08)", 
                border: `1px solid ${authError.includes("success") || authError.includes("successful") ? "var(--accent-emerald)" : "var(--accent-rose)"}`, 
                color: authError.includes("success") || authError.includes("successful") ? "var(--accent-emerald)" : "var(--accent-rose)", 
                padding: "12px", 
                borderRadius: "10px", 
                fontSize: "0.85rem", 
                textAlign: "center",
                fontWeight: "500"
              }}>
                {authError}
              </div>
            )}
            
            <div>
              <label style={{ display: "block", color: "var(--color-text-secondary)", fontSize: "0.85rem", fontWeight: "600", marginBottom: "8px" }}>Username</label>
              <input 
                type="text" 
                required 
                value={usernameInput} 
                onChange={(e) => setUsernameInput(e.target.value)}
                placeholder="Enter username" 
                className="input-premium"
                style={{ width: "100%", padding: "12px 16px" }}
              />
            </div>

            <div>
              <label style={{ display: "block", color: "var(--color-text-secondary)", fontSize: "0.85rem", fontWeight: "600", marginBottom: "8px" }}>Password</label>
              <input 
                type="password" 
                required 
                value={passwordInput} 
                onChange={(e) => setPasswordInput(e.target.value)}
                placeholder="Enter password" 
                className="input-premium"
                style={{ width: "100%", padding: "12px 16px" }}
              />
            </div>

            <button 
              type="submit" 
              disabled={authLoading}
              className="btn-primary"
              style={{ padding: "14px", marginTop: "8px", fontSize: "0.95rem" }}
            >
              {authLoading ? (
                <>
                  <span style={{ width: "16px", height: "16px", border: "2px solid rgba(255,255,255,0.3)", borderTopColor: "white", borderRadius: "50%", display: "inline-block", animation: "spin 0.8s linear infinite", marginRight: "6px" }}></span>
                  Validating...
                </>
              ) : authView === "login" ? "Sign In" : "Create Account"}
            </button>
          </form>

          <div style={{ textAlign: "center", marginTop: "24px", fontSize: "0.88rem" }}>
            <span style={{ color: "var(--color-text-secondary)" }}>
              {authView === "login" ? "Don't have an account? " : "Already have an account? "}
            </span>
            <button 
              onClick={() => { setAuthView(authView === "login" ? "register" : "login"); setAuthError(""); }}
              style={{ background: "none", border: "none", color: "var(--accent-violet)", fontWeight: "600", cursor: "pointer", textDecoration: "underline" }}
            >
              {authView === "login" ? "Sign Up" : "Sign In"}
            </button>
          </div>
        </div>
      </div>
    );
  }

  // --- Main Workspace Render View ---
  return (
    <div style={{ display: "flex", minHeight: "100vh", background: "var(--bg-primary)", color: "var(--color-text-primary)" }}>
      {/* 1. Sidebar Navigation */}
      <aside className="glass-panel" style={{ width: "260px", minWidth: "260px", borderRadius: "0", borderTop: "none", borderBottom: "none", borderLeft: "none", display: "flex", flexDirection: "column", padding: "28px 20px" }}>
        {/* Brand */}
        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "36px" }}>
          <div style={{ background: "var(--accent-gradient)", padding: "8px", borderRadius: "12px" }}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 2a10 10 0 0 1 7.54 16.59l-1.42-1.42A8 8 0 1 0 12 20v2a10 10 0 0 1-10-10C2 6.48 6.48 2 12 2z"></path>
              <path d="M12 6a6 6 0 1 1-6 6 6 6 0 0 1 6-6zm0 2a4 4 0 1 0 4 4 4 4 0 0 0-4-4z"></path>
            </svg>
          </div>
          <span style={{ fontSize: "1.4rem", fontWeight: "800", background: "var(--accent-gradient)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent", letterSpacing: "-0.5px" }}>QueryMind</span>
        </div>

        {/* Database Selector Widget */}
        <div style={{ marginBottom: "28px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
            <span style={{ fontSize: "0.75rem", color: "var(--color-text-muted)", fontWeight: "800", letterSpacing: "0.8px", textTransform: "uppercase" }}>Active Schema</span>
            <button onClick={() => setShowRegisterDbModal(true)} style={{ background: "none", border: "none", color: "var(--accent-emerald)", fontSize: "0.8rem", cursor: "pointer", fontWeight: "700" }}>+ Connect</button>
          </div>
          {dbLoading ? (
            <div style={{ color: "var(--color-text-muted)", fontSize: "0.85rem", padding: "6px" }}>Loading databases...</div>
          ) : (
            <select 
              value={activeDb?.id || ""} 
              onChange={(e) => selectDatabase(Number(e.target.value))}
              style={{ 
                width: "100%", 
                padding: "10px 12px", 
                background: "rgba(255,255,255,0.04)", 
                border: "1px solid var(--border-color)", 
                borderRadius: "8px", 
                color: "var(--color-text-primary)", 
                outline: "none", 
                fontSize: "0.9rem", 
                cursor: "pointer" 
              }}
            >
              {databases.map(db => (
                <option key={db.id} value={db.id} style={{ background: "var(--bg-secondary)", color: "var(--color-text-primary)" }}>{db.name}</option>
              ))}
            </select>
          )}
          {activeDb && (
            <div style={{ display: "flex", alignItems: "center", gap: "6px", marginTop: "10px", fontSize: "0.75rem" }}>
              <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: activeDb.reindexed ? "var(--accent-amber)" : "var(--accent-emerald)", display: "inline-block" }}></span>
              <span style={{ color: "var(--color-text-secondary)" }}>
                Fingerprint: <code style={{ color: "var(--accent-violet)", fontWeight: "600" }}>{activeDb.schema_hash?.substring(0, 8)}</code>
              </span>
            </div>
          )}
        </div>

        {/* Navigation Tabs */}
        <nav style={{ display: "flex", flexDirection: "column", gap: "6px", flexGrow: "1" }}>
          <button 
            onClick={() => setActiveTab("query")}
            className={`nav-link ${activeTab === "query" ? "active" : ""}`}
          >
            <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
            Workspace
          </button>

          <button 
            onClick={() => setActiveTab("history")}
            className={`nav-link ${activeTab === "history" ? "active" : ""}`}
          >
            <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Query History
          </button>

          <button 
            onClick={() => setActiveTab("schema")}
            className={`nav-link ${activeTab === "schema" ? "active" : ""}`}
          >
            <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 7v10c0 2.21 3.58 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.58 4 8 4s8-1.79 8-4M4 7c0-2.21 3.58-4 8-4s8 1.79 8 4m0 5c0 2.21-3.58 4-8 4s-8-1.79-8-4" />
            </svg>
            Schema Browser
          </button>

          <button 
            onClick={() => setActiveTab("analytics")}
            className={`nav-link ${activeTab === "analytics" ? "active" : ""}`}
          >
            <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 002 2h2a2 2 0 002-2z" />
            </svg>
            System Health
          </button>
        </nav>

        {/* Theme Toggler & Footer */}
        <div style={{ display: "flex", flexDirection: "column", gap: "14px", borderTop: "1px solid var(--border-color)", paddingTop: "20px" }}>
          {/* Theme switcher */}
          <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="btn-secondary"
            style={{ padding: "8px", fontSize: "0.85rem", justifyContent: "center" }}
          >
            {theme === "dark" ? (
              <>
                <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364-6.364l-.707.707M6.343 17.657l-.707.707m0-12.728l.707.707m12.728 12.728l.707-.707M12 8a4 4 0 100 8 4 4 0 000-8z" />
                </svg>
                Light Theme
              </>
            ) : (
              <>
                <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
                </svg>
                Dark Theme
              </>
            )}
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <div style={{ width: "36px", height: "36px", borderRadius: "50%", background: "var(--accent-gradient)", display: "flex", justifyContent: "center", alignItems: "center", fontWeight: "700", fontSize: "0.9rem", color: "white" }}>
              {username.substring(0, 2).toUpperCase()}
            </div>
            <div style={{ overflow: "hidden" }}>
              <div style={{ fontSize: "0.9rem", fontWeight: "600", color: "var(--color-text-primary)", textOverflow: "ellipsis", overflow: "hidden", whiteSpace: "nowrap" }}>{username}</div>
              <div style={{ fontSize: "0.75rem", color: "var(--color-text-secondary)" }}>Console User</div>
            </div>
          </div>
          
          <button 
            onClick={handleLogout}
            style={{ width: "100%", padding: "10px", border: "1px solid var(--border-color)", background: "none", borderRadius: "8px", color: "var(--accent-rose)", fontWeight: "600", cursor: "pointer", fontSize: "0.85rem", transition: "var(--transition-smooth)" }}
            onMouseOver={(e) => e.currentTarget.style.background = "rgba(244,63,94,0.08)"}
            onMouseOut={(e) => e.currentTarget.style.background = "none"}
          >
            Sign Out
          </button>
        </div>
      </aside>

      {/* 2. Main Content Grid */}
      <main style={{ flexGrow: "1", padding: "40px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "30px" }}>
        
        {/* TAB 1: QUERY WORKSPACE */}
        {activeTab === "query" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "24px" }} className="fade-in">
            {/* Top Workspace Banner */}
            <div>
              <h1 style={{ fontSize: "2rem", fontWeight: "800", letterSpacing: "-0.5px" }}>AI SQL Console</h1>
              <p style={{ color: "var(--color-text-secondary)", fontSize: "0.9rem", marginTop: "4px" }}>Ask questions in plain English to generated secure, validated read-only results.</p>
            </div>

            {/* Centered Search Console */}
            <form onSubmit={handleAskQuery} className="glass-panel" style={{ padding: "20px", display: "flex", flexDirection: "column", gap: "15px" }}>
              <div style={{ display: "flex", gap: "12px", alignItems: "stretch" }}>
                <div style={{ position: "relative", flexGrow: "1", display: "flex", alignItems: "center" }}>
                  <svg style={{ position: "absolute", left: "16px", color: "var(--color-text-muted)" }} width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                  </svg>
                  <input 
                    type="text"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask anything about your database (e.g. 'Show me the top 5 customers by spent')"
                    className="input-premium"
                    style={{ flexGrow: "1", padding: "14px 20px 14px 48px", fontSize: "0.98rem" }}
                  />
                </div>
                
                {/* Engine Selector */}
                <select 
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  style={{ 
                    padding: "10px 15px", 
                    background: "rgba(255,255,255,0.04)", 
                    border: "1px solid var(--border-color)", 
                    borderRadius: "10px", 
                    color: "var(--color-text-primary)", 
                    cursor: "pointer",
                    outline: "none"
                  }}
                >
                  <option value="mock" style={{ background: "var(--bg-secondary)", color: "var(--color-text-primary)" }}>Mock Engine (Fast)</option>
                  <option value="openai" style={{ background: "var(--bg-secondary)", color: "var(--color-text-primary)" }}>GPT-4o Engine</option>
                </select>

                <button 
                  type="submit"
                  disabled={queryLoading}
                  className="btn-primary"
                  style={{ padding: "12px 28px", minWidth: "140px" }}
                >
                  {queryLoading ? (
                    <>
                      <span style={{ width: "16px", height: "16px", border: "2px solid rgba(255,255,255,0.3)", borderTopColor: "white", borderRadius: "50%", display: "inline-block", animation: "spin 0.8s linear infinite", marginRight: "6px" }}></span>
                      Analyzing...
                    </>
                  ) : "Run Query"}
                </button>
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", color: "var(--color-text-muted)" }}>
                <span>Safe Playground: Only SELECT actions are permitted.</span>
                <span>DB Type: SQLite Connected</span>
              </div>
            </form>

            {/* Error alerts */}
            {queryError && (
              <div style={{ background: "rgba(244,63,94,0.08)", border: "1px solid var(--accent-rose)", color: "var(--accent-rose)", padding: "16px", borderRadius: "12px", fontSize: "0.9rem" }} className="fade-in">
                <h4 style={{ fontWeight: "700", marginBottom: "4px" }}>Execution & Safety Validation Alert:</h4>
                <p>{queryError}</p>
              </div>
            )}

            {/* Loading Indicator */}
            {queryLoading && (
              <div style={{ display: "flex", flexDirection: "column", alignItems: "center", padding: "60px 40px" }} className="fade-in">
                <div style={{ width: "45px", height: "45px", border: "4px solid rgba(124, 58, 237, 0.1)", borderTopColor: "var(--accent-violet)", borderRadius: "50%", animation: "spin 1s infinite linear" }}></div>
                <p style={{ color: "var(--color-text-secondary)", marginTop: "20px", fontSize: "0.92rem", fontWeight: "500" }}>Querying schemas and validating safe parameters...</p>
              </div>
            )}

            {/* Main Split View Result Container */}
            {queryResult && (
              <div style={{ display: "grid", gridTemplateColumns: "7fr 3fr", gap: "28px", alignItems: "start" }} className="fade-in">
                
                {/* LEFT PANEL (70%) - Primary Results Table */}
                <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
                  <div className="glass-panel" style={{ padding: "24px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "18px" }}>
                      <div>
                        <h3 style={{ fontSize: "1.2rem", fontWeight: "800" }}>Query Results</h3>
                        <p style={{ color: "var(--color-text-muted)", fontSize: "0.82rem", marginTop: "2px" }}>
                          Returned {queryResult.rows ? queryResult.rows.length : 0} items in {queryResult.execution_time_ms} ms.
                        </p>
                      </div>
                      {queryResult.success && queryResult.rows && queryResult.rows.length > 0 && (
                        <button 
                          onClick={() => exportToCSV("querymind_results.csv", queryResult.columns, queryResult.rows)}
                          className="btn-secondary"
                          style={{ padding: "8px 16px", fontSize: "0.82rem" }}
                        >
                          <svg width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24" style={{ marginRight: "4px" }}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                          </svg>
                          Export CSV
                        </button>
                      )}
                    </div>

                    {!queryResult.success || !queryResult.rows || queryResult.rows.length === 0 ? (
                      <div style={{ textAlign: "center", padding: "60px 20px", color: "var(--color-text-muted)" }}>
                        <svg width="36" height="36" fill="none" stroke="currentColor" strokeWidth="1.5" viewBox="0 0 24 24" style={{ marginBottom: "12px", opacity: 0.5 }}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 13.5h3.86a2.25 2.25 0 012.008 1.24l.885 1.77a2.25 2.25 0 002.007 1.24h1.98a2.25 2.25 0 002.007-1.24l.885-1.77a2.25 2.25 0 012.007-1.24h3.86m-18 0h18a2.25 2.25 0 012.25 2.25v4.25A2.25 2.25 0 0118 21.75H6a2.25 2.25 0 01-2.25-2.25V15.75A2.25 2.25 0 012.25 13.5z" />
                        </svg>
                        <p style={{ fontSize: "0.9rem" }}>No matching rows returned from execution database.</p>
                      </div>
                    ) : (
                      <>
                        <div style={{ overflowX: "auto", border: "1px solid var(--border-color)", borderRadius: "10px" }}>
                          <table className="results-table">
                            <thead>
                              <tr>
                                {queryResult.columns.map((col: string, idx: number) => {
                                  const isSorted = sortConfig?.key === col;
                                  return (
                                    <th key={idx} onClick={() => handleSort(col)} style={{ cursor: "pointer" }}>
                                      <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                                        {col}
                                        <span style={{ fontSize: "0.7rem", color: isSorted ? "var(--accent-violet)" : "var(--color-text-muted)" }}>
                                          {isSorted ? (sortConfig.direction === "asc" ? "▲" : "▼") : "↕"}
                                        </span>
                                      </div>
                                    </th>
                                  );
                                })}
                              </tr>
                            </thead>
                            <tbody>
                              {currentRows.map((row: any, rIdx: number) => (
                                <tr key={rIdx}>
                                  {queryResult.columns.map((col: string, cIdx: number) => (
                                    <td key={cIdx}>
                                      {row[col] !== null && row[col] !== undefined ? String(row[col]) : (
                                        <span style={{ color: "var(--color-text-muted)", fontStyle: "italic" }}>NULL</span>
                                      )}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>

                        {/* Pagination Footer */}
                        {totalPages > 1 && (
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "20px", fontSize: "0.82rem", color: "var(--color-text-secondary)" }}>
                            <span>Showing {indexOfFirstRow + 1} - {Math.min(indexOfLastRow, sortedRows.length)} of {sortedRows.length} records</span>
                            <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                              <button 
                                disabled={currentPage === 1}
                                onClick={() => setCurrentPage(currentPage - 1)}
                                className="btn-secondary"
                                style={{ padding: "6px 12px", fontSize: "0.8rem", minWidth: "0" }}
                              >
                                Prev
                              </button>
                              <span style={{ padding: "0 4px", fontWeight: "600" }}>Page {currentPage} of {totalPages}</span>
                              <button 
                                disabled={currentPage === totalPages}
                                onClick={() => setCurrentPage(currentPage + 1)}
                                className="btn-secondary"
                                style={{ padding: "6px 12px", fontSize: "0.8rem", minWidth: "0" }}
                              >
                                Next
                              </button>
                            </div>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>

                {/* RIGHT PANEL (30%) - Stack of Collapsible Accordion Cards */}
                <div style={{ display: "flex", flexDirection: "column" }}>
                  
                  {/* Card 1: Generated SQL */}
                  <div className={`accordion-item ${expandedCards.sql ? "expanded" : ""}`}>
                    <button className="accordion-header" onClick={() => toggleAccordion("sql")}>
                      <span>1. Generated SQL Query</span>
                      <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24" style={{ transform: expandedCards.sql ? "rotate(180deg)" : "rotate(0)", transition: "var(--transition-smooth)" }}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </button>
                    <div className="accordion-content">
                      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: "8px" }}>
                        <button 
                          onClick={() => { navigator.clipboard.writeText(queryResult.generated_sql); alert("SQL Query copied!"); }}
                          className="btn-secondary"
                          style={{ padding: "4px 8px", fontSize: "0.75rem", minWidth: "0", borderRadius: "6px" }}
                        >
                          Copy
                        </button>
                      </div>
                      <pre style={{ overflowX: "auto", background: "rgba(0,0,0,0.25)", padding: "12px", borderRadius: "8px", fontSize: "0.8rem", fontFamily: "var(--font-sans)", lineHeight: "1.4" }}>
                        <code dangerouslySetInnerHTML={{ __html: highlightSQL(queryResult.generated_sql) }}></code>
                      </pre>
                    </div>
                  </div>

                  {/* Card 2: Query Explanation */}
                  <div className={`accordion-item ${expandedCards.explanation ? "expanded" : ""}`}>
                    <button className="accordion-header" onClick={() => toggleAccordion("explanation")}>
                      <span>2. Query Explanation</span>
                      <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24" style={{ transform: expandedCards.explanation ? "rotate(180deg)" : "rotate(0)", transition: "var(--transition-smooth)" }}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </button>
                    <div className="accordion-content">
                      <div style={{ 
                        fontSize: "0.88rem", 
                        lineHeight: "1.5", 
                        color: "var(--color-text-secondary)", 
                        whiteSpace: "pre-wrap", 
                        wordBreak: "break-word" 
                      }}>
                        {queryResult.explanation}
                      </div>
                    </div>
                  </div>

                  {/* Card 3: Query Planner Card */}
                  <div className={`accordion-item ${expandedCards.metadata ? "expanded" : ""}`}>
                    <button className="accordion-header" onClick={() => toggleAccordion("metadata")}>
                      <span>3. Planner Metadata</span>
                      <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24" style={{ transform: expandedCards.metadata ? "rotate(180deg)" : "rotate(0)", transition: "var(--transition-smooth)" }}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </button>
                    <div className="accordion-content" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                      
                      {/* Badges/Chips */}
                      <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
                        {queryResult.plan && (
                          <>
                            <div className="badge-chip">
                              <span style={{ color: "var(--color-text-muted)" }}>Complexity:</span>
                              <strong style={{ color: queryResult.plan.estimated_complexity === "high" ? "var(--accent-rose)" : queryResult.plan.estimated_complexity === "medium" ? "var(--accent-amber)" : "var(--accent-emerald)" }}>
                                {queryResult.plan.estimated_complexity.toUpperCase()}
                              </strong>
                            </div>

                            <div className="badge-chip">
                              <span style={{ color: "var(--color-text-muted)" }}>Joins:</span>
                              <strong>{queryResult.plan.joins}</strong>
                            </div>

                            {queryResult.plan.limit_applied && (
                              <div className="badge-chip" style={{ background: "rgba(217,119,6,0.08)", borderColor: "var(--accent-amber)", color: "var(--accent-amber)" }}>
                                ⚠️ Safety Limit Applied
                              </div>
                            )}
                          </>
                        )}

                        <div className="badge-chip">
                          <span style={{ color: "var(--color-text-muted)" }}>Latency:</span>
                          <strong>{queryResult.execution_time_ms} ms</strong>
                        </div>

                        {queryResult.cache_hit && (
                          <div className="badge-chip" style={{ background: "rgba(16,185,129,0.08)", borderColor: "var(--accent-emerald)", color: "var(--accent-emerald)" }}>
                            ⚡ Redis Cache Hit
                          </div>
                        )}
                      </div>

                      {/* Planner Table details list */}
                      {queryResult.plan && queryResult.plan.tables && queryResult.plan.tables.length > 0 && (
                        <div style={{ marginTop: "6px", fontSize: "0.8rem", borderTop: "1px solid var(--border-color)", paddingTop: "8px" }}>
                          <span style={{ color: "var(--color-text-muted)", display: "block", marginBottom: "4px" }}>Tables Evaluated:</span>
                          <div style={{ display: "flex", gap: "6px" }}>
                            {queryResult.plan.tables.map((t: string, idx: number) => (
                              <span key={idx} style={{ background: "rgba(124, 58, 237, 0.05)", border: "1px solid var(--border-color)", borderRadius: "4px", padding: "2px 6px", fontFamily: "monospace", color: "var(--accent-violet)" }}>{t}</span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Card 4: Schema Context Card */}
                  <div className={`accordion-item ${expandedCards.schema ? "expanded" : ""}`}>
                    <button className="accordion-header" onClick={() => toggleAccordion("schema")}>
                      <span>4. Retrieved Schema Context</span>
                      <svg width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24" style={{ transform: expandedCards.schema ? "rotate(180deg)" : "rotate(0)", transition: "var(--transition-smooth)" }}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </button>
                    <div className="accordion-content">
                      {(() => {
                        // Get only tables involved in the query plan, or fallback to all if empty
                        const planTables = queryResult.plan?.tables || [];
                        const filteredSchema = activeSchema.filter(t => planTables.includes(t.table_name));
                        const displaySchema = filteredSchema.length > 0 ? filteredSchema : activeSchema;

                        if (displaySchema.length === 0) {
                          return <div style={{ color: "var(--color-text-muted)", fontSize: "0.8rem" }}>No Schema Context retrieved.</div>;
                        }

                        return (
                          <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                            {displaySchema.map((item, idx) => (
                              <div key={idx} style={{ fontSize: "0.8rem", background: "rgba(0,0,0,0.1)", padding: "10px", borderRadius: "8px", border: "1px solid var(--border-color)" }}>
                                <div style={{ fontWeight: "700", color: "var(--accent-violet)" }}>{item.table_name}</div>
                                <div style={{ fontSize: "0.72rem", color: "var(--color-text-muted)", marginTop: "2px" }}>{item.description}</div>
                                <div style={{ display: "flex", flexWrap: "wrap", gap: "4px", marginTop: "8px" }}>
                                  {item.columns.map((col: any, cIdx: number) => (
                                    <span key={cIdx} style={{ background: "rgba(255,255,255,0.03)", border: "1px solid var(--border-color)", borderRadius: "4px", padding: "1px 4px", fontSize: "0.7rem", color: "var(--color-text-secondary)" }}>
                                      {col.name} ({col.type})
                                    </span>
                                  ))}
                                </div>
                              </div>
                            ))}
                          </div>
                        );
                      })()}
                    </div>
                  </div>

                </div>

              </div>
            )}
          </div>
        )}

        {/* TAB 2: QUERY HISTORY */}
        {activeTab === "history" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "24px" }} className="fade-in">
            <div>
              <h1 style={{ fontSize: "2rem", fontWeight: "800", letterSpacing: "-0.5px" }}>History Log</h1>
              <p style={{ color: "var(--color-text-secondary)", fontSize: "0.9rem", marginTop: "4px" }}>Audit records of queries compiled on active database connections.</p>
            </div>

            {historyLoading ? (
              <div style={{ color: "var(--color-text-muted)", padding: "20px" }}>Compiling audit history...</div>
            ) : historyList.length === 0 ? (
              <div className="glass-panel" style={{ padding: "60px 20px", textAlign: "center", color: "var(--color-text-muted)" }}>
                No past queries logged. Go to the workspace tab to test the system!
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                {historyList.map((item) => (
                  <div key={item.id} className="glass-panel fade-in" style={{ padding: "24px", display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "24px" }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: "10px", flexGrow: "1" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                        <span style={{ fontSize: "1.05rem", fontWeight: "800", color: "var(--color-text-primary)" }}>{item.question}</span>
                        <span style={{ 
                          padding: "2px 8px", 
                          borderRadius: "4px", 
                          fontSize: "0.7rem", 
                          fontWeight: "700", 
                          background: item.success ? "rgba(16,185,129,0.08)" : "rgba(225,29,72,0.08)", 
                          color: item.success ? "var(--accent-emerald)" : "var(--accent-rose)",
                          border: `1px solid ${item.success ? "rgba(16,185,129,0.15)" : "rgba(225,29,72,0.15)"}`
                        }}>
                          {item.success ? "PASSED" : "BLOCKED"}
                        </span>
                        <span style={{ fontSize: "0.78rem", color: "var(--color-text-muted)" }}>{item.timestamp}</span>
                      </div>
                      
                      {/* Generated SQL highlight block */}
                      <pre style={{ background: "rgba(0,0,0,0.2)", padding: "12px", borderRadius: "8px", fontSize: "0.8rem", overflowX: "auto" }}>
                        <code dangerouslySetInnerHTML={{ __html: highlightSQL(item.generated_sql) }}></code>
                      </pre>
                      
                      {item.explanation && (
                        <div style={{ fontSize: "0.85rem", color: "var(--color-text-secondary)", marginTop: "4px" }}>
                          <strong style={{ color: "var(--color-text-primary)" }}>Summary:</strong> {item.explanation}
                        </div>
                      )}
                      
                      {item.error_message && (
                        <div style={{ fontSize: "0.8rem", color: "var(--accent-rose)", fontStyle: "italic", borderLeft: "2px solid var(--accent-rose)", paddingLeft: "8px" }}>
                          Engine Alert: {item.error_message}
                        </div>
                      )}
                    </div>

                    <button 
                      onClick={() => handleRerunQuery(item)}
                      className="btn-primary"
                      style={{ padding: "8px 16px", fontSize: "0.82rem", whiteSpace: "nowrap" }}
                    >
                      Run Again
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: SCHEMA EXPLORER */}
        {activeTab === "schema" && (
          <div style={{ display: "flex", gap: "28px" }} className="fade-in">
            {/* Sidebar Tables list */}
            <div className="glass-panel" style={{ width: "300px", padding: "20px", display: "flex", flexDirection: "column", gap: "15px", maxHeight: "calc(100vh - 160px)", overflowY: "auto" }}>
              <h3 style={{ fontSize: "0.8rem", fontWeight: "800", color: "var(--color-text-muted)", letterSpacing: "1px", textTransform: "uppercase" }}>Tables in Schema</h3>
              
              {schemaLoading ? (
                <div style={{ color: "var(--color-text-muted)", fontSize: "0.85rem" }}>Loading schemas...</div>
              ) : activeSchema.length === 0 ? (
                <div style={{ color: "var(--color-text-muted)", fontSize: "0.85rem" }}>No schema registered.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                  {activeSchema.map((table) => (
                    <button
                      key={table.table_name}
                      onClick={() => previewTableDataAction(table.table_name)}
                      style={{ 
                        width: "100%", 
                        padding: "12px 14px", 
                        background: selectedPreviewTable === table.table_name ? "rgba(124, 58, 237, 0.06)" : "none", 
                        border: "1px solid " + (selectedPreviewTable === table.table_name ? "rgba(124, 58, 237, 0.2)" : "transparent"), 
                        borderRadius: "8px", 
                        color: selectedPreviewTable === table.table_name ? "var(--accent-violet)" : "var(--color-text-secondary)", 
                        cursor: "pointer", 
                        textAlign: "left", 
                        fontSize: "0.9rem", 
                        transition: "var(--transition-smooth)" 
                      }}
                    >
                      <strong style={{ display: "block", color: selectedPreviewTable === table.table_name ? "var(--color-text-primary)" : "var(--color-text-secondary)" }}>{table.table_name}</strong>
                      <span style={{ fontSize: "0.75rem", color: "var(--color-text-muted)" }}>{table.columns.length} columns registered</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Right Pane Details */}
            <div style={{ flexGrow: "1", display: "flex", flexDirection: "column", gap: "24px" }}>
              {selectedPreviewTable ? (
                <>
                  {/* Active table info rendering */}
                  {(() => {
                    const tableInfo = activeSchema.find(s => s.table_name === selectedPreviewTable);
                    if (!tableInfo) return null;
                    return (
                      <div className="glass-panel" style={{ padding: "24px", display: "flex", flexDirection: "column", gap: "20px" }}>
                        <div>
                          <h2 style={{ fontSize: "1.5rem", fontWeight: "800" }}>{tableInfo.table_name}</h2>
                          <p style={{ color: "var(--color-text-secondary)", fontSize: "0.85rem", marginTop: "4px" }}>{tableInfo.description}</p>
                        </div>

                        {/* Columns list */}
                        <div>
                          <h4 style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", textTransform: "uppercase", marginBottom: "12px", letterSpacing: "0.5px" }}>Columns Schema</h4>
                          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                            {tableInfo.columns.map((c: any, cIdx: number) => (
                              <div key={cIdx} style={{ background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-color)", padding: "10px 14px", borderRadius: "8px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                                <div>
                                  <strong style={{ fontSize: "0.9rem", color: "var(--color-text-primary)" }}>{c.name}</strong>
                                  <span style={{ fontSize: "0.75rem", color: "var(--color-text-muted)", marginLeft: "8px" }}>{c.type}</span>
                                </div>
                                <div style={{ display: "flex", gap: "6px" }}>
                                  {c.is_primary_key && <span style={{ background: "rgba(124, 58, 237, 0.08)", color: "var(--accent-violet)", border: "1px solid rgba(124, 58, 237, 0.15)", padding: "2px 6px", borderRadius: "4px", fontSize: "0.65rem", fontWeight: "700" }}>PK</span>}
                                  {c.is_foreign_key && <span style={{ background: "rgba(16,185,129,0.08)", color: "var(--accent-emerald)", border: "1px solid rgba(16,185,129,0.15)", padding: "2px 6px", borderRadius: "4px", fontSize: "0.65rem", fontWeight: "700" }}>FK → {c.reference_table}</span>}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>

                        {/* Relationships */}
                        {tableInfo.relationships.length > 0 && (
                          <div style={{ borderTop: "1px solid var(--border-color)", paddingTop: "16px" }}>
                            <h4 style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", textTransform: "uppercase", marginBottom: "8px", letterSpacing: "0.5px" }}>Relationships</h4>
                            <ul style={{ paddingLeft: "18px", fontSize: "0.85rem", color: "var(--color-text-secondary)", display: "flex", flexDirection: "column", gap: "6px" }}>
                              {tableInfo.relationships.map((rel: string, rIdx: number) => (
                                <li key={rIdx}>{rel}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    );
                  })()}

                  {/* Sample rows preview */}
                  <div className="glass-panel" style={{ padding: "24px" }}>
                    <h3 style={{ fontSize: "1.05rem", fontWeight: "800", marginBottom: "15px" }}>Data Preview (First 10 records)</h3>
                    
                    {!previewTableData ? (
                      <div style={{ color: "var(--color-text-muted)", fontSize: "0.9rem" }}>Loading sample records...</div>
                    ) : previewTableData.rows.length === 0 ? (
                      <div style={{ color: "var(--color-text-muted)", fontSize: "0.9rem" }}>Empty database table.</div>
                    ) : (
                      <div style={{ overflowX: "auto", border: "1px solid var(--border-color)", borderRadius: "10px" }}>
                        <table className="results-table">
                          <thead>
                            <tr style={{ background: "rgba(0,0,0,0.02)" }}>
                              {previewTableData.columns.map((c: string, cIdx: number) => (
                                <th key={cIdx}>{c}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {previewTableData.rows.map((row: any, rIdx: number) => (
                              <tr key={rIdx}>
                                {previewTableData.columns.map((c: string, cIdx: number) => (
                                  <td key={cIdx}>
                                    {row[c] !== null && row[c] !== undefined ? String(row[c]) : (
                                      <span style={{ color: "var(--color-text-muted)", fontStyle: "italic" }}>NULL</span>
                                    )}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <div className="glass-panel" style={{ padding: "60px 20px", textAlign: "center", color: "var(--color-text-muted)" }}>
                  Select a registered table from the left browser pane to inspect details.
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 4: ANALYTICS DASHBOARD */}
        {activeTab === "analytics" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "30px" }} className="fade-in">
            <div>
              <h1 style={{ fontSize: "2rem", fontWeight: "800", letterSpacing: "-0.5px" }}>System Metrics</h1>
              <p style={{ color: "var(--color-text-secondary)", fontSize: "0.9rem", marginTop: "4px" }}>Execution latencies, cache distributions, and API compiler transaction logs.</p>
            </div>

            {analyticsLoading ? (
              <div style={{ color: "var(--color-text-muted)", padding: "20px" }}>Compiling metrics dashboard...</div>
            ) : !analyticsData || analyticsData.total_queries === 0 ? (
              <div className="glass-panel" style={{ padding: "60px 20px", textAlign: "center", color: "var(--color-text-muted)" }}>
                No query execution records found yet. Submit NLP requests to populate dashboard charts.
              </div>
            ) : (
              <>
                {/* KPI Card Grid */}
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "20px" }}>
                  <div className="kpi-card">
                    <span style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", fontWeight: "700", letterSpacing: "0.5px" }}>TOTAL QUERIES</span>
                    <strong style={{ fontSize: "2.2rem", color: "var(--color-text-primary)", fontWeight: "800" }}>{analyticsData.total_queries}</strong>
                  </div>

                  <div className="kpi-card">
                    <span style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", fontWeight: "700", letterSpacing: "0.5px" }}>AVG LATENCY</span>
                    <strong style={{ fontSize: "2.2rem", color: "var(--accent-violet)", fontWeight: "800" }}>{analyticsData.avg_latency_ms} ms</strong>
                  </div>

                  <div className="kpi-card">
                    <span style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", fontWeight: "700", letterSpacing: "0.5px" }}>CACHE HIT RATIO</span>
                    <strong style={{ fontSize: "2.2rem", color: "var(--accent-emerald)", fontWeight: "800" }}>{analyticsData.cache_hit_ratio} %</strong>
                  </div>

                  <div className="kpi-card">
                    <span style={{ fontSize: "0.8rem", color: "var(--color-text-muted)", fontWeight: "700", letterSpacing: "0.5px" }}>SUCCESS RATE</span>
                    <strong style={{ fontSize: "2.2rem", color: "var(--accent-amber)", fontWeight: "800" }}>{analyticsData.success_rate} %</strong>
                  </div>
                </div>

                {/* SVG Performance Charts */}
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "24px" }}>
                  
                  {/* Latency Line Graph */}
                  <div className="glass-panel" style={{ padding: "24px" }}>
                    <h3 style={{ fontSize: "1.05rem", fontWeight: "800", marginBottom: "16px" }}>Query Latency History (Past 15 requests)</h3>
                    <div style={{ height: "220px", width: "100%" }}>
                      {(() => {
                        const history = [...analyticsData.recent_activity].reverse();
                        const pointsCount = history.length;
                        if (pointsCount === 0) return null;
                        
                        const maxVal = Math.max(...history.map(h => h.execution_time_ms), 50);
                        const pad = 30;
                        const w = 500;
                        const h = 200;
                        
                        const coords = history.map((item, idx) => {
                          const x = pad + (idx * (w - 2 * pad)) / Math.max(pointsCount - 1, 1);
                          const y = (h - pad) - (item.execution_time_ms * (h - 2 * pad)) / maxVal;
                          return { x, y };
                        });
                        
                        const linePath = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x} ${c.y}`).join(" ");
                        const areaPath = pointsCount > 0 
                          ? `${linePath} L ${coords[coords.length - 1].x} ${h - pad} L ${coords[0].x} ${h - pad} Z` 
                          : "";

                        return (
                          <svg viewBox={`0 0 ${w} ${h}`} width="100%" height="100%">
                            <defs>
                              <linearGradient id="chart-area-gradient" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0%" stopColor="var(--accent-violet)" stopOpacity="0.3" />
                                <stop offset="100%" stopColor="var(--accent-violet)" stopOpacity="0.0" />
                              </linearGradient>
                            </defs>
                            <g className="chart-grid">
                              <line x1={pad} y1={pad} x2={w - pad} y2={pad} />
                              <line x1={pad} y1={h / 2} x2={w - pad} y2={h / 2} />
                              <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} />
                            </g>
                            {pointsCount > 1 && (
                              <>
                                <path d={areaPath} className="chart-area" />
                                <path d={linePath} className="chart-line" />
                                {coords.map((c, i) => (
                                  <circle key={i} cx={c.x} cy={c.y} r="4" fill="var(--bg-primary)" stroke="var(--accent-violet)" strokeWidth="2.5" />
                                ))}
                              </>
                            )}
                            <text x={pad} y={h - 10} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">Oldest</text>
                            <text x={w - pad - 28} y={h - 10} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">Latest</text>
                            <text x={8} y={pad + 3} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">{maxVal}ms</text>
                            <text x={8} y={h - pad} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">0ms</text>
                          </svg>
                        );
                      })()}
                    </div>
                  </div>

                  {/* Cache & Data Volume Chart */}
                  <div className="glass-panel" style={{ padding: "24px" }}>
                    <h3 style={{ fontSize: "1.05rem", fontWeight: "800", marginBottom: "16px" }}>Query Data Throughput (Rows Returned)</h3>
                    <div style={{ height: "220px", width: "100%" }}>
                      {(() => {
                        const history = [...analyticsData.recent_activity].reverse();
                        const count = history.length;
                        if (count === 0) return null;

                        const maxRows = Math.max(...history.map(h => h.rows_returned), 10);
                        const pad = 30;
                        const w = 500;
                        const h = 200;

                        // Bar spacing
                        const chartW = w - 2 * pad;
                        const chartH = h - 2 * pad;
                        const barWidth = Math.max(4, Math.floor(chartW / count) - 8);

                        return (
                          <svg viewBox={`0 0 ${w} ${h}`} width="100%" height="100%">
                            <g className="chart-grid">
                              <line x1={pad} y1={pad} x2={w - pad} y2={pad} />
                              <line x1={pad} y1={h / 2} x2={w - pad} y2={h / 2} />
                              <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} />
                            </g>
                            {history.map((item, idx) => {
                              const x = pad + idx * (chartW / count) + 4;
                              const barHeight = (item.rows_returned * chartH) / maxRows;
                              const y = h - pad - barHeight;

                              return (
                                <g key={idx}>
                                  <rect
                                    x={x}
                                    y={y}
                                    width={barWidth}
                                    height={Math.max(barHeight, 2)}
                                    fill="var(--accent-emerald)"
                                    rx="2"
                                    opacity="0.85"
                                  />
                                </g>
                              );
                            })}
                            <text x={pad} y={h - 10} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">Oldest</text>
                            <text x={w - pad - 28} y={h - 10} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">Latest</text>
                            <text x={8} y={pad + 3} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">{maxRows} rows</text>
                            <text x={8} y={h - pad} fill="var(--color-text-muted)" fontSize="9" fontWeight="600">0</text>
                          </svg>
                        );
                      })()}
                    </div>
                  </div>

                </div>

                {/* Most common questions */}
                <div className="glass-panel" style={{ padding: "24px" }}>
                  <h3 style={{ fontSize: "1.05rem", fontWeight: "800", marginBottom: "16px" }}>Top Frequent Queries</h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                    {analyticsData.most_common_questions.map((q: any, idx: number) => (
                      <div key={idx} style={{ display: "flex", justifyContent: "space-between", background: "rgba(255,255,255,0.02)", border: "1px solid var(--border-color)", padding: "12px 18px", borderRadius: "10px", alignItems: "center" }}>
                        <span style={{ fontSize: "0.9rem", color: "var(--color-text-primary)", fontWeight: "500" }}>{q.question}</span>
                        <span style={{ background: "rgba(124, 58, 237, 0.08)", color: "var(--accent-violet)", border: "1px solid rgba(124, 58, 237, 0.15)", padding: "4px 10px", borderRadius: "6px", fontSize: "0.75rem", fontWeight: "700" }}>{q.count} calls</span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        )}

      </main>

      {/* Database Connect Modal */}
      {showRegisterDbModal && (
        <div style={{ position: "fixed", top: "0", left: "0", right: "0", bottom: "0", background: "rgba(0,0,0,0.6)", backdropFilter: "blur(4px)", display: "flex", justifyContent: "center", alignItems: "center", zIndex: 100 }}>
          <form onSubmit={handleRegisterDb} className="glass-panel fade-in" style={{ width: "100%", maxWidth: "440px", padding: "30px", display: "flex", flexDirection: "column", gap: "20px" }}>
            <h3 style={{ fontSize: "1.25rem", fontWeight: "800" }}>Connect SQLite Database</h3>
            
            <div>
              <label style={{ display: "block", color: "var(--color-text-secondary)", fontSize: "0.85rem", fontWeight: "600", marginBottom: "8px" }}>Database Name Alias</label>
              <input 
                type="text" 
                required 
                value={newDbName} 
                onChange={(e) => setNewDbName(e.target.value)}
                placeholder="e.g. Production Sales" 
                className="input-premium"
                style={{ width: "100%", padding: "10px 12px" }}
              />
            </div>

            <div>
              <label style={{ display: "block", color: "var(--color-text-secondary)", fontSize: "0.85rem", fontWeight: "600", marginBottom: "8px" }}>Path inside workspace</label>
              <input 
                type="text" 
                required 
                value={newDbPath} 
                onChange={(e) => setNewDbPath(e.target.value)}
                placeholder="e.g. shared_data/ecommerce_sales.db" 
                className="input-premium"
                style={{ width: "100%", padding: "10px 12px" }}
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "10px", marginTop: "10px" }}>
              <button 
                type="button" 
                onClick={() => setShowRegisterDbModal(false)}
                className="btn-secondary"
                style={{ padding: "10px 16px", fontSize: "0.85rem" }}
              >
                Cancel
              </button>
              <button 
                type="submit" 
                className="btn-primary"
                style={{ padding: "10px 22px", fontSize: "0.85rem" }}
              >
                Connect DB
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
