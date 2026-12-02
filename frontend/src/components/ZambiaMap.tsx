import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";

export type MapPoint = {
  geography_id: string;
  geography_name: string;
  latitude: number | null;
  longitude: number | null;
  balance_tonnes: number | null;
  balance_status: string;
  risk_level: string;
};

function riskColor(risk: string): string {
  if (risk === "high") return "#e11d48";
  if (risk === "medium") return "#f59e0b";
  if (risk === "low") return "#059669";
  return "#64748b";
}

function riskLabel(risk: string): string {
  if (risk === "high") return "High risk";
  if (risk === "medium") return "Medium risk";
  if (risk === "low") return "Low risk";
  return "Insufficient data";
}

export function ZambiaMap({ points }: { points: MapPoint[] }) {
  const valid = (points || []).filter(
    (point) => point.latitude !== null && point.longitude !== null
  );
  const maxBalance = Math.max(1, ...valid.map((point) => Math.abs(point.balance_tonnes || 0)));

  return (
    <div
      role="region"
      aria-label={`District supply and food-security map with ${valid.length} plotted districts`}
      className="h-[360px] w-full overflow-hidden rounded-lg border border-slate-200"
    >
      <table className="sr-only">
        <caption>District supply balance and risk signal</caption>
        <thead>
          <tr>
            <th scope="col">District</th>
            <th scope="col">Supply balance (tonnes)</th>
            <th scope="col">Status</th>
            <th scope="col">Risk signal</th>
          </tr>
        </thead>
        <tbody>
          {valid.map((point) => (
            <tr key={point.geography_id}>
              <th scope="row">{point.geography_name}</th>
              <td>
                {point.balance_tonnes === null
                  ? "Not available"
                  : point.balance_tonnes.toLocaleString()}
              </td>
              <td>{point.balance_status}</td>
              <td>{riskLabel(point.risk_level)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <MapContainer
        center={[-13.6, 27.85]}
        zoom={6}
        scrollWheelZoom={false}
        style={{ height: "100%", width: "100%" }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {valid.map((point) => {
          const balance = Math.abs(point.balance_tonnes || 0);
          const radius = 8 + 12 * Math.sqrt(balance / maxBalance);
          return (
            <CircleMarker
              key={point.geography_id}
              center={[point.latitude as number, point.longitude as number]}
              radius={radius}
              pathOptions={{
                color: riskColor(point.risk_level),
                fillColor: riskColor(point.risk_level),
                fillOpacity: 0.72,
                weight: 2,
              }}
            >
              <Popup>
                <div className="min-w-44 text-sm">
                  <p className="font-semibold text-slate-800">{point.geography_name}</p>
                  <p className="mt-1 text-slate-600">
                    Supply balance:{" "}
                    <span className="font-semibold">
                      {point.balance_tonnes === null
                        ? "—"
                        : `${point.balance_tonnes.toLocaleString()} t`}
                    </span>
                  </p>
                  <p className="text-slate-600">Status: {point.balance_status}</p>
                  <p className="text-slate-600">Risk signal: {point.risk_level}</p>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}
