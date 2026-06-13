#!/usr/bin/env python3
"""
Fix Stuck Analyses - Utility Script

This script fixes analyses that are stuck in "running" state
when the worker has actually completed.

Usage:
    python fix_stuck_analyses.py
"""

import sqlite3
import sys
from datetime import datetime, timedelta

def fix_stuck_analyses():
    """Find and fix analyses stuck in running state"""
    
    print("="*60)
    print("FIX STUCK ANALYSES")
    print("="*60)
    
    try:
        conn = sqlite3.connect("analysis_history.db")
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Find analyses stuck in "running" state for more than 5 minutes
        cursor.execute('''
            SELECT id, analysis_name, status, progress, created_at, updated_at
            FROM analysis_runs
            WHERE status = 'running'
            ORDER BY created_at DESC
        ''')
        
        stuck_analyses = cursor.fetchall()
        
        if not stuck_analyses:
            print("\n✅ No stuck analyses found!")
            conn.close()
            return
        
        print(f"\n⚠️  Found {len(stuck_analyses)} potentially stuck analyses:\n")
        
        for i, analysis in enumerate(stuck_analyses, 1):
            print(f"{i}. ID: {analysis['id']}")
            print(f"   Name: {analysis['analysis_name']}")
            print(f"   Progress: {analysis['progress']}%")
            print(f"   Created: {analysis['created_at']}")
            print(f"   Updated: {analysis['updated_at']}")
            print()
        
        print("Options:")
        print("1. Mark all as 'failed' (safe - preserves data)")
        print("2. Check worker completion and update status")
        print("3. Cancel (do nothing)")
        
        choice = input("\nEnter choice (1-3): ").strip()
        
        if choice == "1":
            # Mark all as failed
            for analysis in stuck_analyses:
                cursor.execute('''
                    UPDATE analysis_runs 
                    SET status = 'failed', 
                        notes = 'Marked as failed by fix_stuck_analyses.py',
                        updated_at = ?
                    WHERE id = ?
                ''', (datetime.now().isoformat(), analysis['id']))
            
            conn.commit()
            print(f"\n✅ Marked {len(stuck_analyses)} analyses as 'failed'")
            
        elif choice == "2":
            # Check if worker actually completed
            print("\nChecking worker completion status...")
            
            for analysis in stuck_analyses:
                analysis_id = analysis['id']
                
                # Check if full_report exists (indicates completion)
                cursor.execute('SELECT full_report FROM analysis_runs WHERE id = ?', (analysis_id,))
                row = cursor.fetchone()
                
                if row and row['full_report']:
                    # Has report - mark as completed
                    cursor.execute('''
                        UPDATE analysis_runs 
                        SET status = 'completed', 
                            progress = 100,
                            updated_at = ?
                        WHERE id = ?
                    ''', (datetime.now().isoformat(), analysis_id))
                    print(f"  ✅ Analysis {analysis_id}: Marked as completed (has report)")
                else:
                    # No report - mark as failed
                    cursor.execute('''
                        UPDATE analysis_runs 
                        SET status = 'failed',
                            notes = 'No report found - marked as failed',
                            updated_at = ?
                        WHERE id = ?
                    ''', (datetime.now().isoformat(), analysis_id))
                    print(f"  ❌ Analysis {analysis_id}: Marked as failed (no report)")
            
            conn.commit()
            print(f"\n✅ Updated {len(stuck_analyses)} analyses")
            
        else:
            print("\n❌ Cancelled - no changes made")
        
        conn.close()
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

def list_recent_analyses():
    """List recent analyses for debugging"""
    try:
        conn = sqlite3.connect("analysis_history.db")
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, analysis_name, status, progress, created_at
            FROM analysis_runs
            ORDER BY created_at DESC
            LIMIT 10
        ''')
        
        analyses = cursor.fetchall()
        
        print("\n" + "="*60)
        print("RECENT ANALYSES (Last 10)")
        print("="*60)
        
        for analysis in analyses:
            status_icon = {
                'completed': '✅',
                'failed': '❌',
                'running': '⏳'
            }.get(analysis['status'], '❓')
            
            print(f"\n{status_icon} ID: {analysis['id']}")
            print(f"   Name: {analysis['analysis_name']}")
            print(f"   Status: {analysis['status']}")
            print(f"   Progress: {analysis['progress']}%")
            print(f"   Created: {analysis['created_at']}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print("\n🔧 Analysis Fixer Utility\n")
    
    # Show recent analyses first
    list_recent_analyses()
    
    print("\n" + "="*60)
    input("Press Enter to check for stuck analyses...")
    
    fix_stuck_analyses()
    
    print("\n✅ Done!")
    print("\nRestart your frontend to see updated statuses.")
