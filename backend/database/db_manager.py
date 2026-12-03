import os
import json
import sqlite3
import httpx
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "renvision.db")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

class DBManager:
    @staticmethod
    def get_connection():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    @classmethod
    def initialize_db(cls):
        conn = cls.get_connection()
        cursor = conn.cursor()
        
        # 1. projects
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            room_type TEXT NOT NULL,
            original_image_url TEXT,
            reference_bed_width REAL,
            created_at TEXT NOT NULL
        )
        """)
        
        # 2. room_analysis
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS room_analysis (
            project_id TEXT PRIMARY KEY,
            detected_objects TEXT NOT NULL,
            dimensions TEXT NOT NULL,
            current_style TEXT NOT NULL,
            storage_rating TEXT NOT NULL,
            lighting_rating TEXT NOT NULL,
            confidence_scores TEXT NOT NULL,
            spatial_map TEXT NOT NULL,
            analysis_json TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
        """)
        
        # 3. design_constraints
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS design_constraints (
            project_id TEXT PRIMARY KEY,
            budget REAL NOT NULL,
            style TEXT NOT NULL,
            priorities TEXT NOT NULL,
            keeps TEXT NOT NULL,
            changes TEXT NOT NULL,
            removes TEXT NOT NULL,
            adds TEXT,
            extra_json TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
        """)
        
        # 4. design_versions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS design_versions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            version_number INTEGER NOT NULL,
            cost REAL NOT NULL,
            plan TEXT NOT NULL,
            constraints TEXT NOT NULL,
            scores TEXT NOT NULL,
            image_url TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
        """)
        
        conn.commit()
        for stmt in (
            "ALTER TABLE room_analysis ADD COLUMN analysis_json TEXT",
            "ALTER TABLE design_constraints ADD COLUMN adds TEXT",
            "ALTER TABLE design_constraints ADD COLUMN extra_json TEXT",
        ):
            try:
                cursor.execute(stmt)
                conn.commit()
            except sqlite3.OperationalError:
                pass
        conn.close()
        
        # Optionally try to initialize tables in Supabase if configured
        # Note: In a production Supabase setup, tables are typically configured via the SQL Editor UI.
        # But we will write functions that sync local SQLite records to Supabase tables.
        print("Database initialized locally.")

    @classmethod
    async def _sync_to_supabase(cls, table: str, data: dict):
        if not SUPABASE_URL or not SUPABASE_KEY:
            return
        
        url = f"{SUPABASE_URL}/rest/v1/{table}"
        headers = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates"
        }
        try:
            async with httpx.AsyncClient() as client:
                # Postgrest upsert works when primary key is provided
                response = await client.post(url, json=data, headers=headers)
                print(f"Supabase sync status for {table}: {response.status_code}")
        except Exception as e:
            print(f"Failed to sync to Supabase {table}: {e}")

    @classmethod
    async def create_project(cls, project_id: str, name: str, room_type: str, original_image_url: str = None, reference_bed_width: float = None):
        created_at = datetime.now().isoformat()
        
        # Save locally
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO projects (id, name, room_type, original_image_url, reference_bed_width, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (project_id, name, room_type, original_image_url, reference_bed_width, created_at)
        )
        conn.commit()
        conn.close()

        # Sync to Supabase
        await cls._sync_to_supabase("projects", {
            "id": project_id,
            "name": name,
            "room_type": room_type,
            "original_image_url": original_image_url,
            "reference_bed_width": reference_bed_width,
            "created_at": created_at
        })

    @classmethod
    async def get_project(cls, project_id: str):
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None

    @classmethod
    async def save_room_analysis(cls, project_id: str, analysis: dict):
        # Convert JSON objects to strings
        detected_objects = json.dumps(analysis.get("detected_objects", []))
        confidence_scores = json.dumps(analysis.get("confidence_scores", {}))
        spatial_map = json.dumps(analysis.get("spatial_map", []))

        conn = cls.get_connection()
        cursor = conn.cursor()
        analysis_json = json.dumps(analysis)
        cursor.execute(
            """INSERT OR REPLACE INTO room_analysis 
            (project_id, detected_objects, dimensions, current_style, storage_rating, lighting_rating, confidence_scores, spatial_map, analysis_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                detected_objects,
                analysis.get("dimensions", ""),
                analysis.get("current_style", ""),
                analysis.get("storage_rating", ""),
                analysis.get("lighting_rating", ""),
                confidence_scores,
                spatial_map,
                analysis_json,
            )
        )
        conn.commit()
        conn.close()

        # Sync to Supabase
        await cls._sync_to_supabase("room_analysis", {
            "project_id": project_id,
            "detected_objects": analysis.get("detected_objects", []),
            "dimensions": analysis.get("dimensions", ""),
            "current_style": analysis.get("current_style", ""),
            "storage_rating": analysis.get("storage_rating", ""),
            "lighting_rating": analysis.get("lighting_rating", ""),
            "confidence_scores": analysis.get("confidence_scores", {}),
            "spatial_map": analysis.get("spatial_map", [])
        })

    @classmethod
    async def get_room_analysis(cls, project_id: str):
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM room_analysis WHERE project_id = ?", (project_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            data = dict(row)
            data["detected_objects"] = json.loads(data["detected_objects"])
            data["confidence_scores"] = json.loads(data["confidence_scores"])
            data["spatial_map"] = json.loads(data["spatial_map"])
            raw_json = data.get("analysis_json")
            if raw_json:
                try:
                    full = json.loads(raw_json)
                    if isinstance(full, dict):
                        merged = dict(data)
                        merged.update(full)
                        merged["detected_objects"] = full.get("detected_objects") or data["detected_objects"]
                        merged["confidence_scores"] = full.get("confidence_scores") or data["confidence_scores"]
                        merged["spatial_map"] = full.get("spatial_map") or data["spatial_map"]
                        return merged
                except json.JSONDecodeError:
                    pass
            return data
        return None

    @classmethod
    async def save_constraints(cls, project_id: str, constraints: dict):
        priorities = json.dumps(constraints.get("priorities", {}))
        keeps = json.dumps(constraints.get("keeps", []))
        changes = json.dumps(constraints.get("changes", []))
        removes = json.dumps(constraints.get("removes", []))
        adds = json.dumps(constraints.get("adds", []))
        known = {"budget", "style", "priorities", "keeps", "changes", "removes", "adds", "project_id"}
        extra = {k: v for k, v in (constraints or {}).items() if k not in known}
        extra_json = json.dumps(extra)

        conn = cls.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """INSERT OR REPLACE INTO design_constraints
                (project_id, budget, style, priorities, keeps, changes, removes, adds, extra_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    project_id,
                    constraints.get("budget", 0.0),
                    constraints.get("style", ""),
                    priorities,
                    keeps,
                    changes,
                    removes,
                    adds,
                    extra_json,
                )
            )
        except sqlite3.OperationalError:
            cursor.execute(
                """INSERT OR REPLACE INTO design_constraints
                (project_id, budget, style, priorities, keeps, changes, removes, adds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    project_id,
                    constraints.get("budget", 0.0),
                    constraints.get("style", ""),
                    priorities,
                    keeps,
                    changes,
                    removes,
                    adds,
                )
            )
        conn.commit()
        conn.close()

        # Sync to Supabase
        await cls._sync_to_supabase("design_constraints", {
            "project_id": project_id,
            "budget": constraints.get("budget", 0.0),
            "style": constraints.get("style", ""),
            "priorities": constraints.get("priorities", {}),
            "keeps": constraints.get("keeps", []),
            "changes": constraints.get("changes", []),
            "removes": constraints.get("removes", []),
            "adds": constraints.get("adds", []),
            "extra_json": extra,
        })

    @classmethod
    async def get_constraints(cls, project_id: str):
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM design_constraints WHERE project_id = ?", (project_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            data = dict(row)
            data["priorities"] = json.loads(data["priorities"])
            data["keeps"] = json.loads(data["keeps"])
            data["changes"] = json.loads(data["changes"])
            data["removes"] = json.loads(data["removes"])
            if data.get("adds"):
                try:
                    data["adds"] = json.loads(data["adds"])
                except (TypeError, json.JSONDecodeError):
                    data["adds"] = []
            else:
                data["adds"] = []
            extra_raw = data.pop("extra_json", None)
            if extra_raw:
                try:
                    extra = json.loads(extra_raw) if isinstance(extra_raw, str) else extra_raw
                    if isinstance(extra, dict):
                        data.update(extra)
                except (TypeError, json.JSONDecodeError):
                    pass
            return data
        return None

    @classmethod
    async def save_version(cls, version_id: str, project_id: str, version_number: int, cost: float, plan: list, constraints: dict, scores: dict, image_url: str = None):
        created_at = datetime.now().isoformat()
        
        plan_str = json.dumps(plan)
        constraints_str = json.dumps(constraints)
        scores_str = json.dumps(scores)

        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO design_versions 
            (id, project_id, version_number, cost, plan, constraints, scores, image_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                version_id,
                project_id,
                version_number,
                cost,
                plan_str,
                constraints_str,
                scores_str,
                image_url,
                created_at
            )
        )
        conn.commit()
        conn.close()

        # Sync to Supabase
        await cls._sync_to_supabase("design_versions", {
            "id": version_id,
            "project_id": project_id,
            "version_number": version_number,
            "cost": cost,
            "plan": plan,
            "constraints": constraints,
            "scores": scores,
            "image_url": image_url,
            "created_at": created_at
        })

    @classmethod
    async def get_versions(cls, project_id: str):
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM design_versions WHERE project_id = ? ORDER BY version_number ASC", (project_id,))
        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            data = dict(row)
            data["plan"] = json.loads(data["plan"])
            data["constraints"] = json.loads(data["constraints"])
            data["scores"] = json.loads(data["scores"])
            results.append(data)
        return results

    @classmethod
    async def get_version_by_number(cls, project_id: str, version_number: int):
        conn = cls.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM design_versions WHERE project_id = ? AND version_number = ?", (project_id, version_number))
        row = cursor.fetchone()
        conn.close()

        if row:
            data = dict(row)
            data["plan"] = json.loads(data["plan"])
            data["constraints"] = json.loads(data["constraints"])
            data["scores"] = json.loads(data["scores"])
            return data
        return None
