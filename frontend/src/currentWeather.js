const coordinates = { Pune:[18.5204,73.8567], Mumbai:[19.076,72.8777], Delhi:[28.6139,77.209], Chennai:[13.0827,80.2707], Guwahati:[26.1445,91.7362] };
const fields = "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day";
export const interval = 15 * 60_000;
export function currentUrl(city) {
  const [latitude,longitude] = coordinates[city];
  return "https://api.open-meteo.com/v1/forecast?" + new URLSearchParams({latitude,longitude,current:fields,timezone:"GMT",timeformat:"unixtime",wind_speed_unit:"ms"});
}
function condition(code,day) {
  if (code===0 || code===1) return [day ? "clear":"night",code===0 ? "Clear":"Mainly clear"];
  if (code===2) return ["partly","Partly cloudy"];
  if (code===3) return ["overcast","Overcast"];
  if ([45,48].includes(code)) return ["fog","Fog"];
  if ([95,96,99].includes(code)) return ["storm","Thunderstorm"];
  if ([51,53,55,56,57].includes(code)) return ["drizzle","Drizzle"];
  if ([61,63,65,66,67,80,81,82].includes(code)) return [[65,67,82].includes(code)?"heavy":[61,80].includes(code)?"drizzle":"rain",code>=80?"Rain showers":code>=66?"Freezing rain":"Rain"];
  if ([71,73,75,77,85,86].includes(code)) return ["overcast","Snow"];
  throw Error("Unsupported weather code");
}
export function parseCurrent(city,body,updated=Date.now()) {
  const c=body.current, u=body.current_units, [lat,lon]=coordinates[city];
  if (!Number.isFinite(body.latitude) || !Number.isFinite(body.longitude) || Math.abs(body.latitude-lat)>.5 || Math.abs(body.longitude-lon)>.5 ||
      !c || !u || !fields.split(",").every(k=>Number.isFinite(c[k])) || !Number.isInteger(c.time) || c.time*1000>updated+60000 ||
      ![0,1].includes(c.is_day) || c.relative_humidity_2m<0 || c.relative_humidity_2m>100 || c.wind_speed_10m<0 ||
      u.temperature_2m!=="\u00b0C" || u.apparent_temperature!=="\u00b0C" || u.relative_humidity_2m!=="%" || u.wind_speed_10m!=="m/s" || u.time!=="unixtime") throw Error("Invalid current weather");
  const [theme,label]=condition(c.weather_code,c.is_day);
  return {...c,city,updated,valid:c.time*1000,theme,label};
}
