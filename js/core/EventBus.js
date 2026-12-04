// Minimal pub/sub used to decouple viewer, plan and UI modules.
// Future phases (guided tours, time of day, VR...) subscribe to the same events.
export class EventBus {
  constructor() { this.map = new Map(); }
  on(type, fn) {
    if (!this.map.has(type)) this.map.set(type, new Set());
    this.map.get(type).add(fn);
    return () => this.map.get(type).delete(fn);
  }
  emit(type, detail) {
    const set = this.map.get(type);
    if (set) for (const fn of [...set]) fn(detail);
  }
}

// Events used across the app:
//   'viewpoint:request'  {id}                      -> ask the app to travel to a viewpoint
//   'viewpoint:enter'    {point, from}             -> a viewpoint became active
//   'view:change'        {heading, pitch, fov}     -> camera orientation changed (degrees, heading clockwise from north)
//   'loading'            {progress, label}         -> resource loading progress
