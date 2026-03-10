import { useCallback, useEffect, useMemo, useState } from "react";
import "./app.css";
import { useSupabase } from "./SupabaseProvider.jsx";

const ADMIN_USERNAME = import.meta.env?.VITE_ADMIN_USER ?? "admin";
const ADMIN_PASSWORD = import.meta.env?.VITE_ADMIN_PASS ?? "test";
const TEST_TABLE_NAME = "test";

function maskKey(value) {
  if (!value) {
    return "";
  }
  if (value.length <= 8) {
    return value;
  }
  return `${value.slice(0, 4)}...${value.slice(-4)}`;
}

function parseJson(value) {
  try {
    return JSON.parse(value);
  } catch (error) {
    throw new Error(error.message);
  }
}

function App() {
  const supabase = useSupabase();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authStatus, setAuthStatus] = useState("idle");
  const [authError, setAuthError] = useState(null);
  const [session, setSession] = useState(null);
  const [connectionError, setConnectionError] = useState(null);
  const [connectionRows, setConnectionRows] = useState(null);
  const [isTestingConnection, setIsTestingConnection] = useState(false);

  const [adminTablesData, setAdminTablesData] = useState([]);
  const [isLoadingTables, setIsLoadingTables] = useState(false);
  const [adminError, setAdminError] = useState(null);
  const [tableErrors, setTableErrors] = useState({});
  const [tableForms, setTableForms] = useState({});

  const projectDetails = useMemo(
    () => ({
      url: supabase?.supabaseUrl ?? "unknown",
      key: supabase?.supabaseKey ?? "",
    }),
    [supabase],
  );

  const adminToken = useMemo(() => {
    if (typeof window === "undefined") {
      return "";
    }
    return window.btoa(`${ADMIN_USERNAME}:${ADMIN_PASSWORD}`);
  }, []);

  const adminHeaders = useMemo(() => {
    if (!adminToken) {
      return null;
    }
    return {
      Authorization: `Basic ${adminToken}`,
      "Content-Type": "application/json",
    };
  }, [adminToken]);

  useEffect(() => {
    let isMounted = true;

    supabase.auth.getSession().then(({ data, error }) => {
      if (!isMounted) {
        return;
      }
      if (error) {
        setAuthError(error.message);
        return;
      }
      setSession(data.session ?? null);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_, nextSession) => {
      if (!isMounted) {
        return;
      }
      setSession(nextSession);
    });

    return () => {
      isMounted = false;
      listener?.subscription?.unsubscribe();
    };
  }, [supabase]);

  const handleSignIn = useCallback(
    async (event) => {
      event.preventDefault();
      setAuthStatus("signing-in");
      setAuthError(null);

      const { data, error } = await supabase.auth.signInWithPassword({ email, password });

      if (error) {
        setAuthError(error.message);
        setAuthStatus("error");
        return;
      }

      setSession(data.session ?? null);
      setAuthStatus("signed-in");
    },
    [email, password, supabase],
  );

  const handleSignOut = useCallback(async () => {
    setAuthStatus("signing-out");
    await supabase.auth.signOut();
    setSession(null);
    setAuthStatus("idle");
    setAdminTablesData([]);
    setTableForms({});
    setTableErrors({});
  }, [supabase]);

  const handleTestConnection = useCallback(async () => {
    setIsTestingConnection(true);
    setConnectionError(null);
    setConnectionRows(null);

    const { data, error } = await supabase.from(TEST_TABLE_NAME).select("*").limit(5);

    if (error) {
      setConnectionError(error.message);
    } else {
      setConnectionRows(data ?? []);
    }

    setIsTestingConnection(false);
  }, [supabase]);

  const updateFormValue = useCallback((tableName, field, value) => {
    setTableForms((prev) => {
      const next = { ...prev };
      const current = next[tableName] ?? { newRowJson: "{}", updateRowId: "", updateRowJson: "{}" };
      next[tableName] = { ...current, [field]: value };
      return next;
    });
  }, []);

  const fetchTableData = useCallback(
    async (tableName) => {
      if (!adminHeaders) {
        throw new Error("Admin credentials unavailable");
      }
      const response = await fetch(`/api/admin/tables/${encodeURIComponent(tableName)}?limit=50`, {
        headers: {
          Authorization: adminHeaders.Authorization,
        },
      });

      if (!response.ok) {
        const message = await response.text();
        throw new Error(message || `Failed to load table ${tableName}`);
      }

      const payload = await response.json();
      return {
        name: tableName,
        meta: payload.table ?? { name: tableName, columns: [] },
        rows: payload.rows ?? [],
      };
    },
    [adminHeaders],
  );

  const loadTables = useCallback(async () => {
    if (!adminHeaders) {
      return;
    }

    setIsLoadingTables(true);
    setAdminError(null);
    setTableErrors({});

    try {
      const response = await fetch("/api/admin/tables", {
        headers: {
          Authorization: adminHeaders.Authorization,
        },
      });

      if (!response.ok) {
        const message = await response.text();
        throw new Error(message || "Failed to load tables");
      }

      const payload = await response.json();
      const tables = payload.tables ?? [];
      const initialForms = tables.reduce((acc, table) => {
        acc[table.name] = { newRowJson: "{}", updateRowId: "", updateRowJson: "{}" };
        return acc;
      }, {});
      setTableForms(initialForms);

      const detailed = await Promise.all(
        tables.map(async (table) => {
          try {
            return await fetchTableData(table.name);
          } catch (error) {
            setTableErrors((prev) => ({ ...prev, [table.name]: error.message }));
            return { name: table.name, meta: table, rows: [] };
          }
        }),
      );

      setAdminTablesData(detailed);
    } catch (error) {
      setAdminError(error.message);
      setAdminTablesData([]);
    } finally {
      setIsLoadingTables(false);
    }
  }, [adminHeaders, fetchTableData]);

  const refreshTable = useCallback(
    async (tableName) => {
      try {
        const detail = await fetchTableData(tableName);
        setAdminTablesData((prev) =>
          prev.map((entry) => (entry.name === tableName ? { ...entry, ...detail } : entry)),
        );
        setTableErrors((prev) => ({ ...prev, [tableName]: undefined }));
        setTableForms((prev) => {
          if (prev[tableName]) {
            return prev;
          }
          return {
            ...prev,
            [tableName]: { newRowJson: "{}", updateRowId: "", updateRowJson: "{}" },
          };
        });
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: error.message }));
      }
    },
    [fetchTableData],
  );

  const handleInsertRow = useCallback(
    async (event, tableName) => {
      event.preventDefault();
      if (!adminHeaders) {
        return;
      }

      const form = tableForms[tableName] ?? { newRowJson: "{}" };
      let payload;
      try {
        payload = parseJson(form.newRowJson);
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: `Invalid JSON: ${error.message}` }));
        return;
      }

      try {
        const response = await fetch(`/api/admin/tables/${encodeURIComponent(tableName)}`, {
          method: "POST",
          headers: adminHeaders,
          body: JSON.stringify(payload),
        });

        if (!response.ok) {
          const message = await response.text();
          throw new Error(message || "Insert failed");
        }

        await refreshTable(tableName);
        updateFormValue(tableName, "newRowJson", "{}");
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: error.message }));
      }
    },
    [adminHeaders, refreshTable, tableForms, updateFormValue],
  );

  const handleUpdateRow = useCallback(
    async (event, tableName) => {
      event.preventDefault();
      if (!adminHeaders) {
        return;
      }

      const form = tableForms[tableName] ?? { updateRowId: "", updateRowJson: "{}" };
      if (!form.updateRowId) {
        setTableErrors((prev) => ({ ...prev, [tableName]: "Provide a primary key value to update." }));
        return;
      }

      let payload;
      try {
        payload = parseJson(form.updateRowJson);
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: `Invalid JSON: ${error.message}` }));
        return;
      }

      try {
        const response = await fetch(
          `/api/admin/tables/${encodeURIComponent(tableName)}/${encodeURIComponent(form.updateRowId)}`,
          {
            method: "PUT",
            headers: adminHeaders,
            body: JSON.stringify(payload),
          },
        );

        if (!response.ok) {
          const message = await response.text();
          throw new Error(message || "Update failed");
        }

        await refreshTable(tableName);
        updateFormValue(tableName, "updateRowJson", "{}");
        updateFormValue(tableName, "updateRowId", "");
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: error.message }));
      }
    },
    [adminHeaders, refreshTable, tableForms, updateFormValue],
  );

  const handleDeleteRow = useCallback(
    async (tableName, rowId) => {
      if (!adminHeaders) {
        return;
      }

      try {
        const response = await fetch(
          `/api/admin/tables/${encodeURIComponent(tableName)}/${encodeURIComponent(String(rowId))}`,
          {
            method: "DELETE",
            headers: {
              Authorization: adminHeaders.Authorization,
            },
          },
        );

        if (!response.ok) {
          const message = await response.text();
          throw new Error(message || "Delete failed");
        }

        await refreshTable(tableName);
      } catch (error) {
        setTableErrors((prev) => ({ ...prev, [tableName]: error.message }));
      }
    },
    [adminHeaders, refreshTable],
  );

  useEffect(() => {
    if (session && adminHeaders) {
      loadTables();
    }
  }, [session, adminHeaders, loadTables]);

  return (
    <main className="app">
      <section className="card">
        <h1>Supabase Connection</h1>
        <p>
          Project URL: <code>{projectDetails.url}</code>
        </p>
        <p>
          Anon key: <code>{projectDetails.key ? maskKey(projectDetails.key) : "not set"}</code>
        </p>
        <button type="button" onClick={handleTestConnection} disabled={isTestingConnection}>
          {isTestingConnection ? "Testing connection..." : `Test connection against ${TEST_TABLE_NAME}`}
        </button>
        {connectionError && <p className="error">Connection error: {connectionError}</p>}
        {connectionRows && (
          <div className="results">
            <p>
              Retrieved {connectionRows.length} row(s) from <code>{TEST_TABLE_NAME}</code>.
            </p>
            {connectionRows.length === 0 ? (
              <p>No rows currently exist in this table.</p>
            ) : (
              <ul>
                {connectionRows.map((row, index) => (
                  <li key={row.id ?? index}>
                    <pre>{JSON.stringify(row, null, 2)}</pre>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="card">
        <h2>Supabase Email Auth</h2>
        <form className="auth-form" onSubmit={handleSignIn}>
          <label>
            Email
            <input
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              placeholder="Enter password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          <button type="submit" disabled={authStatus === "signing-in"}>
            {authStatus === "signing-in" ? "Signing in..." : "Sign in with password"}
          </button>
        </form>
        {authError && <p className="error">{authError}</p>}
        {session && (
          <div className="session-details">
            <p>
              Signed in as <strong>{session.user.email ?? session.user.id}</strong>
            </p>
            <button type="button" onClick={handleSignOut} disabled={authStatus === "signing-out"}>
              {authStatus === "signing-out" ? "Signing out..." : "Sign out"}
            </button>
          </div>
        )}
      </section>

      {session && adminHeaders && (
        <section className="card admin-card">
          <div className="admin-header">
            <h2>Admin Console</h2>
            <button type="button" onClick={loadTables} disabled={isLoadingTables}>
              {isLoadingTables ? "Refreshing..." : "Refresh tables"}
            </button>
          </div>
          {adminError && <p className="error">{adminError}</p>}

          {!isLoadingTables && adminTablesData.length === 0 && !adminError && (
            <p>No tables discovered. Refresh after the API has initialised.</p>
          )}
          <div className="table-grid">
            {adminTablesData.map((table) => {
              const formState = tableForms[table.name] ?? { newRowJson: "{}", updateRowId: "", updateRowJson: "{}" };
              const primaryKey = table.meta?.primary_key?.[0];
              const tableError = tableErrors[table.name];

              return (
                <article className="table-panel" key={table.name}>
                  <header>
                    <div>
                      <h3>{table.name}</h3>
                      {table.meta?.columns && (
                        <p className="meta">Columns: {table.meta.columns.join(", ")}</p>
                      )}
                      {primaryKey && (
                        <p className="meta">
                          Primary key: <code>{primaryKey}</code>
                        </p>
                      )}
                    </div>
                    <button type="button" onClick={() => refreshTable(table.name)} className="subtle-button">
                      Reload
                    </button>
                  </header>

                  {tableError && <p className="error">{tableError}</p>}

                  <div className="table-data">
                    {table.rows.length === 0 ? (
                      <p>No rows available.</p>
                    ) : (
                      <ul>
                        {table.rows.map((row, index) => {
                          const rowId = primaryKey ? row[primaryKey] : index;
                          return (
                            <li key={rowId ?? index}>
                              <pre>{JSON.stringify(row, null, 2)}</pre>
                              {primaryKey && row[primaryKey] !== undefined && (
                                <button type="button" onClick={() => handleDeleteRow(table.name, row[primaryKey])}>
                                  Delete row
                                </button>
                              )}
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </div>

                  <div className="table-actions">
                    <div>
                      <h4>Add row</h4>
                      <form onSubmit={(event) => handleInsertRow(event, table.name)} className="json-form">
                        <textarea
                          value={formState.newRowJson}
                          onChange={(event) => updateFormValue(table.name, "newRowJson", event.target.value)}
                          rows={6}
                          spellCheck={false}
                        />
                        <button type="submit">Insert</button>
                      </form>
                    </div>
                    {primaryKey && (
                      <div>
                        <h4>Update row</h4>
                        <form onSubmit={(event) => handleUpdateRow(event, table.name)} className="json-form">
                          <label className="inline">
                            Primary key
                            <input
                              type="text"
                              value={formState.updateRowId}
                              onChange={(event) => updateFormValue(table.name, "updateRowId", event.target.value)}
                              placeholder={`Enter ${primaryKey}`}
                            />
                          </label>
                          <textarea
                            value={formState.updateRowJson}
                            onChange={(event) => updateFormValue(table.name, "updateRowJson", event.target.value)}
                            rows={6}
                            spellCheck={false}
                          />
                          <button type="submit">Update</button>
                        </form>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </main>
  );
}

export default App;
