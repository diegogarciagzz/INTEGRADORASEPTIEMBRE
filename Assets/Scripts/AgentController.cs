using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class AgentState
{
    public string id;
    public float x, y, z;
    public float yaw;
}
[Serializable]
public class FrameMsg
{
    public string type;
    public double t;
    public int frame;
    public string light;
    public AgentState[] agents;
}

public class AgentController : MonoBehaviour
{
    public GameObject agentPrefab;   // Asigna Cube/Capsule
    public Transform agentsRoot;     // Empty opcional
    public bool logParsed = false;

    Dictionary<string, Transform> map = new Dictionary<string, Transform>();
    TcpClientUnity tcp;

    void Awake()
    {
        tcp = GetComponent<TcpClientUnity>();
        if (tcp == null) tcp = gameObject.AddComponent<TcpClientUnity>();
        tcp.OnLine = HandleLine;
    }

    void HandleLine(string line)
    {
        if (line.StartsWith("{\"type\":\"hello\"")) { Debug.Log("[HELLO] " + line); return; }
        try
        {
            var frame = JsonUtility.FromJson<FrameMsg>(line);
            if (frame != null && frame.agents != null)
            {
                if (logParsed) Debug.Log($"[Frame {frame.frame}] light={frame.light} n={frame.agents.Length}");
                foreach (var a in frame.agents)
                {
                    if (!map.TryGetValue(a.id, out var tr))
                    {
                        var go = agentPrefab != null ? Instantiate(agentPrefab) : GameObject.CreatePrimitive(PrimitiveType.Cube);
                        go.name = a.id;
                        tr = go.transform;
                        if (agentsRoot != null) tr.SetParent(agentsRoot);
                        map[a.id] = tr;
                    }
                    tr.position = new Vector3(a.x, a.y, a.z);
                    tr.rotation = Quaternion.Euler(0f, a.yaw, 0f);
                }
            }
        }
        catch (Exception e)
        {
            Debug.LogWarning("[JSON] Error: " + e.Message);
        }
    }
}
