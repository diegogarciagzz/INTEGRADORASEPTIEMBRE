using System;
using System.Net.Sockets;
using System.IO;
using System.Threading;
using System.Collections.Concurrent;
using UnityEngine;

public class TcpClientUnity : MonoBehaviour
{
    public string host = "127.0.0.1";
    public int port = 1101;
    public bool logRaw = false;

    Thread th;
    volatile bool running;
    ConcurrentQueue<string> q = new ConcurrentQueue<string>();

    public Action<string> OnLine; // handler externo (AgentController)

    void Start()
    {
        running = true;
        th = new Thread(Loop) { IsBackground = true };
        th.Start();
    }
    void OnDestroy()
    {
        running = false;
        try { th?.Join(200); } catch {}
    }

    void Loop()
    {
        while (running)
        {
            try
            {
                using (var cli = new TcpClient(host, port))
                using (var ns = cli.GetStream())
                using (var rd = new StreamReader(ns))
                {
                    Debug.Log("[TCP] Conectado");
                    string line;
                    while (running && (line = rd.ReadLine()) != null)
                    {
                        if (logRaw) Debug.Log("[TCP RX] " + line);
                        q.Enqueue(line);
                    }
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning("[TCP] Error: " + e.Message + " (reintento en 1s)");
                Thread.Sleep(1000);
            }
        }
    }

    void Update()
    {
        while (q.TryDequeue(out var line))
            OnLine?.Invoke(line);
    }
}
