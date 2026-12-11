"use client";

import { useState, useEffect } from "react";

async function request(method, path, body) {

  const res = await fetch("/api" + path, {
    method,
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });

  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }

  return data;

}

function get_time(t) {

  return new Date(t * 1000).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  });

}

export default function Home() {

  const [user, setUser] = useState(null);
  const [message, setMessage] = useState("");

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [updUsername, setUpdUsername] = useState("");

  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState("");
  const [allocations, setAllocations] = useState([]);

  const [nodeType, setNodeType] = useState("");
  const [cores, setCores] = useState("");
  const [hours, setHours] = useState("");
  const [startIn, setStartIn] = useState("");

  function fn_error(err) {

    setMessage(`Error: ${err.message || "An unexpected error occurred."}`);

  }

  async function fn_currentuser() {

    try {

      const u = await request("GET", "/account/current");
      setUser(u);
      await fn_projects();

    } catch (err) {

      setUser(null);
      setProjects([]);
      setAllocations([]);
      setProjectId("");
    }
  }

  async function fn_signup() {

    try {

      if (!username || !password) {
        setMessage("Usage: enter a username and password");
        return;
      }

      const res = await request("POST", "/account/signup", { username, password });
      setMessage(res.success);

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_login() {

    try {

      if (!username || !password) {
        setMessage("Usage: enter a username and password");
        return;
      }

      const res = await request("POST", "/account/login", { username, password });
      setMessage(res.success);
      setPassword("");
      await fn_currentuser();

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_logout() {

    try {

      const res = await request("DELETE", "/account/logout");
      setMessage(res.success);
      await fn_currentuser();

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_updateusername() {

    try {

      if (!updUsername) {
        setMessage("Usage: enter a new username!");
        return;
      }

      const res = await request("PUT", "/account/username", { "username": updUsername });
      setMessage(res.success);
      setUpdUsername("");
      await fn_currentuser();

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_deleteaccount() {

    try {

      const res = await request("DELETE", "/account/delete");
      setMessage(res.success);
      await fn_currentuser();

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_projects() {

    try {

      const list = await request("GET", "/project/get");

      for (const p of list) {
        p.nodetypes = await request("GET", `/nodetypes/get?project_id=${p.project_id}`);
      }

      setProjects(list);

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_allocations(id) {

    try {

      if (!id) {
        setAllocations([]);
        return;
      }

      const list = await request("GET", `/allocation/get?project_id=${id}`);
      setAllocations(list);

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_select(id) {

    setProjectId(id);
    setNodeType("");
    await fn_allocations(id);

  }

  async function fn_allocate() {

    try {

      if (!projectId || !nodeType || !cores || !hours) {
        setMessage("Usage: pick a project, node type, cores and hours");
        return;
      }

      const now = Math.floor(Date.now() / 1000);
      const start = now + Math.round(Number(startIn || 0) * 3600);
      const end = start + Math.round(Number(hours) * 3600);

      const res = await request("POST", "/allocation/create", {
        project_id: Number(projectId),
        node_type: nodeType,
        cores: Number(cores),
        start,
        end,
      });

      setMessage(`${res.success} (allocation id ${res.allocation_id})`);
      await fn_allocations(projectId);

    } catch (err) {

      fn_error(err);
    }
  }

  async function fn_remove(id) {

    try {

      const res = await request("POST", "/allocation/delete", { allocation_id: Number(id) });
      setMessage(res.success);
      await fn_allocations(projectId);

    } catch (err) {

      fn_error(err);
    }
  }

  useEffect(() => {

    fn_currentuser();

  }, []);

  useEffect(() => {

    if (!message) return;

    const timer = setTimeout(() => setMessage(""), 3000);
    return () => clearTimeout(timer);

  }, [message]);

  const project = projects.find((p) => String(p.project_id) === String(projectId));

  const min = allocations.length ? Math.min(...allocations.map((a) => a.start_time)) : 0;
  const max = allocations.length ? Math.max(...allocations.map((a) => a.end_time)) : 0;
  const span = max - min || 1;

  const nodes = {};
  for (const a of allocations) (nodes[a.node_id] ||= { type: a.node_type, items: [] }).items.push(a);

  return (
    <div style={{ padding: 16, fontFamily: "monospace", minHeight: "100vh", background: "#111", color: "#770000" }}>

      <style>{`
        body { margin: 0; background: #770000; }
        button, input, select {
          font-family: monospace;
          font-size: 14px;
          color: #770000;
          background: #1e1e1e;
          border: 1px solid #770000;
          border-radius: 0;
          padding: 4px 8px;
        }
        button { cursor: pointer; }
        button:hover { background: #770000; color: #1e1e1e; }
        input:focus, select:focus { outline: 2px solid #111; outline-offset: 1px; }
        @keyframes drop {
          0%   { transform: translate(-50%, -100%); opacity: 0; }
          10%  { transform: translate(-50%, 0);     opacity: 1; }
          90%  { transform: translate(-50%, 0);     opacity: 1; }
          100% { transform: translate(-50%, -100%); opacity: 0; }
        }
      `}</style>

      <h1>HPC Scheduler</h1>

      {message && (
        <div
          key={message}
          style={{
            position: "fixed",
            top: 0,
            left: "50%",
            transform: "translateX(-50%)",
            maxWidth: "560px",
            padding: "24px 48px",
            fontSize: "18px",
            background: "#1e1e1e",
            color: "#770000",
            border: "1px solid #770000",
            animation: "drop 3s ease-in-out forwards",
            cursor: "pointer",
            zIndex: 1000,
          }}
          onClick={() => setMessage("")}
        >
          {message}
        </div>
      )}

      <h2>Account:</h2>

      {user ? (
        <div>
          <p>{user.username} (id {user.user_id})</p>
          <button onClick={fn_logout}>Log out</button>{" "}
          <button onClick={fn_deleteaccount}>Delete account</button>{" "}
          <input placeholder="username" value={updUsername} onChange={(e) => setUpdUsername(e.target.value)} />{" "}
          <button onClick={fn_updateusername}>Update Username</button>
        </div>
      ) : (
        <div>
          <input placeholder="username" value={username} onChange={(e) => setUsername(e.target.value)} />{" "}
          <input placeholder="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />{" "}
          <button onClick={fn_login}>Log in</button>{" "}
          <button onClick={fn_signup}>Sign up</button>
        </div>
      )}

      {user && (
        <div>

          <h2>Projects:</h2>

          {projects.length === 0 && <p>No projects.</p>}

          <ul style={{ margin: 0, listStyle: "none" }}>
            {projects.map((p) => (
              <li key={p.project_id} style={{ margin: "12px 16px", marginBottom: 12, border: "1px solid #111" }}>
                <button onClick={() => fn_select(String(p.project_id))}>
                  {p.project_id} {p.project_name}
                </button>
                {p.nodetypes.length > 0 ? (
                  <ul style={{ marginTop: 12, marginBottom: 0 }}>
                    {p.nodetypes.map((n) => (
                      <li key={n.node_type} style={{ margin: "2px 0" }}>{n.node_type} (max {n.max_cores} cores)</li>
                    ))}
                  </ul>
                ) : (
                  <ul style={{ marginTop: 12, marginBottom: 0 }}>
                    <li>No node types allowed.</li>
                  </ul>
                )}
              </li>
            ))}
          </ul>

          {project && (
            <div>

              <h2>Create allocation for {project.project_name}:</h2>

              <select value={nodeType} onChange={(e) => setNodeType(e.target.value)}>
                <option value="">node type</option>
                {project.nodetypes.map((n) => (
                  <option key={n.node_type} value={n.node_type}>{n.node_type}</option>
                ))}
              </select>{" "}
              <input placeholder="cores" size={6} value={cores} onChange={(e) => setCores(e.target.value)} />{" "}
              <input placeholder="hours" size={6} value={hours} onChange={(e) => setHours(e.target.value)} />{" "}
              <input placeholder="start in hours" size={12} value={startIn} onChange={(e) => setStartIn(e.target.value)} />{" "}
              <button onClick={fn_allocate}>Allocate</button>

              <h2>Current allocations for {project.project_name}:</h2>

              {allocations.length === 0 ? (
                <p>No allocations for this project.</p>
              ) : (
                <div>

                  <p>Timeline bounds: {get_time(min)} to {get_time(max)}</p>

                  {Object.entries(nodes).map(([nodeId, node]) => (
                    <div key={nodeId} style={{ marginBottom: 16 }}>

                      <div>node {nodeId} ({node.type})</div>

                      <div style={{ position: "relative", height: 16, border: "1px solid #770000" }}>
                        {node.items.map((a) => (
                          <div
                            key={a.allocation_id}
                            style={{
                              position: "absolute",
                              top: 0,
                              bottom: 0,
                              left: `${((a.start_time - min) / span) * 100}%`,
                              width: `${((a.end_time - a.start_time) / span) * 100}%`,
                              background: "#770000",
                            }}
                          />
                        ))}
                      </div>

                      <ul>
                        {node.items.map((a) => (
                          <li key={a.allocation_id}>
                            {a.allocation_id}: {a.cores} cores, {get_time(a.start_time)} to {get_time(a.end_time)}{" "}
                            <button onClick={() => fn_remove(a.allocation_id)}>Remove</button>
                          </li>
                        ))}
                      </ul>

                    </div>
                  ))}

                </div>
              )}

            </div>
          )}

        </div>
      )}

    </div>
  );
}