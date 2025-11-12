# AudioControl Integration

This integration provides support for AudioControl AV receivers (e.g., Concert XR-8S, Maestro X7S).

## Current Status

The integration structure is in place, but the API endpoints need to be determined from the packet capture analysis.

## Packet Capture Analysis

A packet capture file is available at:
`tests/components/audiocontrol/audiocontrol_xr8s-packet-capture.pcapng`

### Findings from Packet Capture

**Control Protocol:**
- **Port**: 40967 (TCP)
- **Protocol**: Binary protocol with JSON payloads
- **Format**: 4-byte length prefix (big-endian) + JSON payload

**Discovered JSON Response Structure:**
```json
{
  "action": "Changed",
  "controls": {
    "volume": {
      "type": "number",
      "mute": false,
      "step": 1.0,
      "min": 0.0,
      "max": 99.0,
      "value": 33,
      "info": {}
    },
    "source": {
      "value": "not_selected",
      "info": {}
    }
  },
  "status": "Success"
}
```

**Key Observations:**
- Volume range: 0-99 (converted to 0-1 for Home Assistant)
- Source can be "not_selected" or a specific input name
- Protocol uses JSON for both commands and responses
- Commands sent during capture:
  1. Power on
  2. Set input source
  3. Volume up
  4. Volume down
  5. Change to different input
  6. Change to another input
  7. Change back to original input
  8. Power off

**Next Steps:**
- Determine exact command format for each operation
- Identify how to query available input sources
- Test connection and command format with actual device

## Device Information from UPnP

From the packet capture, we know:
- **IP Address**: 10.84.86.244 (example from capture)
- **Web Interface**: Port 80
- **UPnP Port**: 44235
- **Model**: Concert XR-8S
- **Manufacturer**: AudioControl
- **Serial Number**: Available in UPnP description (UUID format)

## Implementation Notes

The `receiver.py` file has placeholder methods that need to be implemented with actual API calls:

- `async_update()`: Query device state
- `async_power_on()`: Turn device on
- `async_power_off()`: Turn device off
- `async_set_input()`: Change input source
- `async_volume_up()`: Increase volume
- `async_volume_down()`: Decrease volume
- `async_set_volume()`: Set absolute volume
- `async_mute()`: Mute/unmute

## Testing

Once API endpoints are identified:
1. Update `receiver.py` with actual HTTP calls
2. Test each command individually
3. Verify state updates work correctly
4. Add error handling for network issues

