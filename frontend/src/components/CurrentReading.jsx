import React, { useEffect, useState } from "react";
import { currentUrl, parseCurrent, interval } from "../currentWeather";
const cache = new Map();
export function useCurrentWeather(city) {
  const [reading,setReading]=useState(null);
  useEffect(()=>{
    if (!city) return;
    let active=true, controller;
    async function refresh() {
      controller?.abort();
      const request=new AbortController();
      controller=request;
      const timer=setTimeout(()=>request.abort(),10000);
      try {
        const response=await fetch(currentUrl(city),{signal:request.signal,cache:"no-store"});
        if (!response.ok) throw Error("Provider unavailable");
        const data=parseCurrent(city,await response.json());
        if (active && controller===request) {
          cache.set(city,data);
          setReading({city,data,status:Date.now()-data.valid>2*interval?"stale":"fresh"});
        }
      } catch {
        if (active && controller===request) setReading({city,data:cache.get(city),status:cache.has(city)?"stale":"unavailable"});
      } finally { clearTimeout(timer); }
    }
    setReading({city,data:cache.get(city),status:cache.has(city)?"refreshing":"loading"});
    refresh();
    const timer=setInterval(refresh,interval);
    return ()=>{ active=false; controller?.abort(); clearInterval(timer); };
  },[city]);
  return reading?.city===city ? reading : {status:"loading"};
}
const date = ms => new Date(ms).toLocaleString("en-IN",{timeZone:"Asia/Kolkata",hour12:false})+" IST";
export function CurrentReading({city,reading:{status,data}}) {
  return <section className="panel" aria-label="Current weather">
    <h2>Current weather in {city}</h2><p>Open-Meteo model estimate &middot; {status==="fresh"?"Current":status==="stale"?"Stale reading":status==="unavailable"?"Unavailable":status==="refreshing"?"Updating cached reading":"Loading"}</p>
    {data && <><strong>{data.label} &middot; {data.temperature_2m}&deg;C</strong>
    <p>Feels like {data.apparent_temperature}&deg;C &middot; Humidity {data.relative_humidity_2m}% &middot; Wind {data.wind_speed_10m} m/s</p>
    <small>Valid {date(data.valid)} &middot; Last updated {date(data.updated)}</small></>}
  </section>;
}
