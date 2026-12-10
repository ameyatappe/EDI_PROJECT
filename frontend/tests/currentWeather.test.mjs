import test from "node:test";
import assert from "node:assert/strict";
import {currentUrl,parseCurrent} from "../src/currentWeather.js";
const body={latitude:18.5,longitude:73.9,current:{temperature_2m:20,apparent_temperature:21,relative_humidity_2m:60,wind_speed_10m:2,weather_code:3,is_day:1,time:1800000000},current_units:{temperature_2m:"\u00b0C",apparent_temperature:"\u00b0C",relative_humidity_2m:"%",wind_speed_10m:"m/s",time:"unixtime"}};
test("current weather uses five distinct grid requests",()=>{
 assert.equal(new Set(["Pune","Mumbai","Delhi","Chennai","Guwahati"].map(currentUrl)).size,5);
});
test("current conditions retain valid time and reject wrong-city or invalid readings",()=>{
 const now=body.current.time*1000;
 assert.equal(parseCurrent("Pune",body,now).theme,"overcast");
 assert.equal(parseCurrent("Pune",body,now).valid,now);
 assert.throws(()=>parseCurrent("Delhi",body,now));
 assert.throws(()=>parseCurrent("Pune",{...body,current:{...body.current,temperature_2m:null}},now));
});
