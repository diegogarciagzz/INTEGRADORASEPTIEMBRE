# interseccion.py
# AgentPy (semáforo + 2 autos) + servidor TCP que "pushea" frames NDJSON a Unity.

import socket, json, time, math
import agentpy as ap

# -----------------------
# Parámetros del modelo
# -----------------------
P = {
    'dt': 0.1,         
    'speed': 3.0,       
    'light_period': 3.0,
    'spawn_dist': 20.0,
    'lane_offset': 1.5,  
    
    'light_initial': 'EW',  
    'start_delay_ew': 0.0, 
    'start_delay_ns': 6, 
    'speed_ew': 5.0,        
    'speed_ns': 5.0,        

}

# -----------------------
# Agentes
# -----------------------
class TrafficLight(ap.Agent):
    def setup(self):
        self.state = 'EW'   # 'EW' verde para Este-Oeste; 'NS' verde para Norte-Sur
        self._timer = 0.0

    def step(self):
        self._timer += self.model.p['dt']
        if self._timer >= self.model.p['light_period']:
            self.state = 'NS' if self.state == 'EW' else 'EW'
            self._timer = 0.0

class Vehicle(ap.Agent):
    def setup(self, lane='EW'):
        self.lane = lane
       
        self.speed = self.model.p.get('speed_ew', self.model.p['speed']) if lane == 'EW' \
                     else self.model.p.get('speed_ns', self.model.p['speed'])
    
        self.start_delay = self.model.p['start_delay_ew'] if lane == 'EW' else self.model.p['start_delay_ns']

        self.y = 0.0
        d = self.model.p['spawn_dist']
        off = self.model.p['lane_offset']  

        if self.lane == 'EW':
           
            self.x, self.z = d, +off
            self.dx, self.dz = -1.0, 0.0
            self.stop_x, self.stop_z = 0.5, +off
        else:  
            self.x, self.z = -off, d
            self.dx, self.dz = 0.0, -1.0
            self.stop_x, self.stop_z = -off, 0.5

    def at_stop_line(self):
        eps = 0.25
        if self.lane == 'EW':
            return (self.x <= self.stop_x + eps and self.x >= -0.2
                    and abs(self.z - self.stop_z) < eps)
        else:  # 'NS'
            return (self.z <= self.stop_z + eps and self.z >= -0.2
                    and abs(self.x - self.stop_x) < eps)

    def passed_intersection(self):
        limit = -self.model.p['spawn_dist']
        return (self.lane == 'EW' and self.x <= limit) or (self.lane == 'NS' and self.z <= limit)

    def step(self):
        if self.model.t < self.start_delay:
            return

        dt = self.model.p['dt']
        light = self.model.light

        must_stop = False
        if self.lane == 'EW' and light.state == 'NS' and self.at_stop_line():
            must_stop = True
        if self.lane == 'NS' and light.state == 'EW' and self.at_stop_line():
            must_stop = True

        if not must_stop:
            self.x += self.dx * self.speed * dt
            self.z += self.dz * self.speed * dt

        # Reciclar cuando salen
        if self.passed_intersection():
            d = self.model.p['spawn_dist']
            off = self.model.p['lane_offset']
            if self.lane == 'EW':
                self.x, self.z = d, +off
            else:
                self.x, self.z = -off, d

    def yaw_deg(self):
        return math.degrees(math.atan2(self.dx, self.dz))

    def state_dict(self):
        return {"id": self.id, "x": self.x, "y": self.y, "z": self.z, "yaw": self.yaw_deg()}


# -----------------------
# Modelo AgentPy (bucle manual)
# -----------------------
class IntersectionModel(ap.Model):
    def setup(self):
      
        if not isinstance(self.p, dict):
          
            self.p = dict(self.p)
        # Semáforo
        self.light = TrafficLight(self); self.light.setup()
        # Autos
        self.vehicles = []
        a1 = Vehicle(self); a1.id = "car_EW"; a1.setup(lane='EW')
        a2 = Vehicle(self); a2.id = "car_NS"; a2.setup(lane='NS')
        self.vehicles.extend([a1, a2])
        self.t = 0.0

    def step_once(self):
        self.light.step()
        for v in self.vehicles:
            v.step()
        self.t += self.p['dt']

    def frame_json(self, frame_idx:int):
        return {
            "type": "frame",
            "t": self.t,
            "frame": frame_idx,
            "light": self.light.state,
            "agents": [v.state_dict() for v in self.vehicles]
        }

# -----------------------
# Servidor TCP (push NDJSON)
# -----------------------
def serve(host="127.0.0.1", port=1101, fps=15):
    dt = 1.0 / fps
    model = IntersectionModel(P)  
    model.setup()

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((host, port))
    s.listen(1)
    print(f"[PY] Escuchando en {host}:{port} ...")
    conn, addr = s.accept()
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("[PY] Cliente conectado:", addr)

    hello = {"type": "hello", "msg": "NDJSON 1 linea por frame", "schema": ["id","x","y","z","yaw"]}
    conn.sendall((json.dumps(hello) + "\n").encode("utf-8"))

    frame = 0
    next_t = time.perf_counter()
    try:
        while True:
            model.step_once()
            line = json.dumps(model.frame_json(frame), separators=(",", ":")) + "\n"
            conn.sendall(line.encode("utf-8"))
            print("[PY] TX:", line.strip())

            frame += 1
            next_t += dt
            now = time.perf_counter()
            if next_t > now:
                time.sleep(next_t - now)
            else:
                next_t = now
    except KeyboardInterrupt:
        print("\n[PY] Cerrando...")
    finally:
        try: conn.close()
        except: pass
        s.close()

if __name__ == "__main__":
    serve()
