using System;
using System.Collections.Generic;
using GOAP;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace UgcwAi
{
	// 0.1.6 WIP27 (after Salem Church, 2026-12-04): the reinforcement schedule of the AI's side.
	// The game keeps every scheduled reinforcement in ReinforcementsController.instance (one Reinforcement per group,
	// built from the mission's UnitActionMove objects or from the save). Reinforcement.Data holds the side, the
	// arrival time (fireTime, a game clock DateTime compared with BattleLogic.BattleTime), isFired, the entry formation
	// (startFormation.position), the target formation and the units (prefabUnits[i].initData).
	// Only the AI's own groups are sent: the AI must not learn the player's reinforcements.
	// Fallback: when the controller holds nothing for the AI side, the mission's UnitActionMove objects are read
	// (fireTime in seconds, compared with MissionManager.TimeSinceMissionStart), if they still exist.
	// Snapshot.Build() adds the result as "reinforcements".
	public static class Reinforcements
	{
		private static JArray cache;
		private static float cacheTime = -100f;
		private static string lastLog;

		public static JArray Describe()
		{
			float now = Time.realtimeSinceStartup;
			if (cache != null && now - cacheTime < 5f)
			{
				return cache;
			}
			JArray groups = new JArray();
			string how = "";
			try
			{
				how += Reinforcements.FromController(groups);
			}
			catch (Exception e)
			{
				how += "controller error " + e.Message + "; ";
			}
			if (groups.Count == 0)
			{
				try
				{
					how += Reinforcements.FromMission(groups);
				}
				catch (Exception e)
				{
					how += "mission error " + e.Message + "; ";
				}
			}
			cache = groups;
			cacheTime = now;
			string summary = how + "groups for the AI=" + groups.Count;
			foreach (JToken g in groups)
			{
				summary += " | " + g["source"].ToString() + " fired=" + g["fired"].ToString() + " in=" + (g["fireIn"] ?? "?")
					+ " at=" + (g["start"] ?? "?") + " units=" + ((JArray)g["units"]).Count;
			}
			if (summary != lastLog && !Reinforcements.SameButTime(summary, lastLog))
			{
				lastLog = summary;
				UnityEngine.Debug.Log("[UgcwAi] Reinforcements: " + summary);
			}
			return groups;
		}

		// the log line changes every 5 s with the countdown: log again only when something else changed
		private static bool SameButTime(string a, string b)
		{
			if (a == null || b == null)
			{
				return false;
			}
			return Reinforcements.StripTimes(a) == Reinforcements.StripTimes(b);
		}

		private static string StripTimes(string s)
		{
			string[] parts = s.Split(' ');
			for (int i = 0; i < parts.Length; i++)
			{
				if (parts[i].StartsWith("in="))
				{
					parts[i] = "in=";
				}
			}
			return string.Join(" ", parts);
		}

		private static ESide AiSide()
		{
			return (RuntimeVars.playerSide == ESide.North) ? ESide.South : ESide.North;
		}

		private static string FromController(JArray groups)
		{
			ReinforcementsController rc = ReinforcementsController.instance;
			if (rc == null)
			{
				return "no controller; ";
			}
			Reinforcement.Data[] all = rc.GetData();
			if (all == null)
			{
				return "controller: no data; ";
			}
			ESide ai = Reinforcements.AiSide();
			DateTime clock = DateTime.MinValue;
			bool hasClock = false;
			if (BattleLogic.instance != null)
			{
				clock = BattleLogic.instance.BattleTime;
				hasClock = true;
			}
			int mine = 0;
			for (int i = 0; i < all.Length; i++)
			{
				Reinforcement.Data d = all[i];
				if (d == null || !Reinforcements.IsSide(d, ai))
				{
					continue;
				}
				mine++;
				JObject g = new JObject();
				g["source"] = "controller";
				g["side"] = ai.ToString();
				g["fired"] = d.isFired;
				if (hasClock && d.fireTime.Year > 1)
				{
					g["fireIn"] = Math.Round((d.fireTime - clock).TotalSeconds, 0);
					g["fireClock"] = d.fireTime.ToString("HH:mm");
				}
				if (d.startFormation != null)
				{
					g["start"] = new JArray(Math.Round((double)d.startFormation.position.x, 0), Math.Round((double)d.startFormation.position.y, 0));
				}
				if (d.targetFormation != null)
				{
					g["target"] = new JArray(Math.Round((double)d.targetFormation.position.x, 0), Math.Round((double)d.targetFormation.position.y, 0));
				}
				if (!string.IsNullOrEmpty(d.message))
				{
					g["message"] = d.message;
				}
				JArray units = new JArray();
				if (d.prefabUnits != null)
				{
					for (int j = 0; j < d.prefabUnits.Count; j++)
					{
						Reinforcement.PrefabUnit p = d.prefabUnits[j];
						if (p == null || p.initData == null)
						{
							continue;
						}
						UnitModelInitData u = p.initData;
						JObject ju = new JObject();
						ju["id"] = u.id;
						ju["name"] = u.name;
						ju["kind"] = u.kind.ToString();
						ju["men"] = Math.Round((double)u.hp, 0);
						ju["maxMen"] = Math.Round((double)u.maxHP, 0);
						ju["x"] = Math.Round((double)u.position.x, 0);
						ju["z"] = Math.Round((double)u.position.z, 0);
						ju["tx"] = Math.Round((double)p.targetPosition.x, 0);
						ju["tz"] = Math.Round((double)p.targetPosition.y, 0);
						units.Add(ju);
					}
				}
				g["units"] = units;
				groups.Add(g);
			}
			return "controller: " + all.Length + " group(s), " + mine + " for the AI; ";
		}

		private static bool IsSide(Reinforcement.Data d, ESide ai)
		{
			if (d.side == ai)
			{
				return true;
			}
			if (d.side != ESide.Any && d.side != ESide.Neutral)
			{
				return false;
			}
			// a group without a side: its units decide
			if (d.prefabUnits != null)
			{
				for (int j = 0; j < d.prefabUnits.Count; j++)
				{
					if (d.prefabUnits[j] != null && d.prefabUnits[j].initData != null && d.prefabUnits[j].initData.side == ai)
					{
						return true;
					}
				}
			}
			return false;
		}

		private static string FromMission(JArray groups)
		{
			if (BattleLogic.instance == null || BattleLogic.instance.missionManager == null)
			{
				return "mission: no manager; ";
			}
			MissionManager mm = BattleLogic.instance.missionManager;
			MissionDefinition md = mm.CurrentMission;
			if (md == null)
			{
				return "mission: none; ";
			}
			UnitActionMove[] moves = md.GetComponentsInChildren<UnitActionMove>(true);
			ESide ai = Reinforcements.AiSide();
			float since = mm.TimeSinceMissionStart;
			int mine = 0;
			for (int i = 0; i < moves.Length; i++)
			{
				UnitActionMove m = moves[i];
				if (m == null || m.spawnPoints == null)
				{
					continue;
				}
				JArray units = new JArray();
				float sx = 0f, sz = 0f;
				for (int j = 0; j < m.spawnPoints.Length; j++)
				{
					ReinforcementSpawnPoint sp = m.spawnPoints[j];
					if (sp == null || sp.unit == null || sp.unit.Side != ai)
					{
						continue;
					}
					Vector3 pos = sp.transform.position;
					sx += pos.x;
					sz += pos.z;
					JObject ju = new JObject();
					ju["name"] = sp.unit.Name;
					ju["kind"] = sp.unit.Kind.ToString();
					ju["men"] = Math.Round((double)sp.unit.HP, 0);
					ju["x"] = Math.Round((double)pos.x, 0);
					ju["z"] = Math.Round((double)pos.z, 0);
					units.Add(ju);
				}
				if (units.Count == 0)
				{
					continue;
				}
				mine++;
				JObject g = new JObject();
				g["source"] = "mission";
				g["side"] = ai.ToString();
				g["fired"] = false;
				g["fireIn"] = Math.Round((double)(m.fireTime - since), 0);
				g["maxDelayS"] = m.maxDelayInSeconds;
				g["start"] = new JArray(Math.Round((double)(sx / units.Count), 0), Math.Round((double)(sz / units.Count), 0));
				g["units"] = units;
				groups.Add(g);
			}
			return "mission: " + moves.Length + " move action(s), " + mine + " for the AI; ";
		}
	}
}
