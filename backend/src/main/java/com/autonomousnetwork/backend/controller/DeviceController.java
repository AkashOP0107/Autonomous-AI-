package com.autonomousnetwork.backend.controller;

import com.autonomousnetwork.backend.dto.DeviceRequest;
import com.autonomousnetwork.backend.entity.Device;
import com.autonomousnetwork.backend.service.DeviceService;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/devices")
@CrossOrigin(origins = "*")
public class DeviceController {

    private final DeviceService service;

    public DeviceController(DeviceService service) {
        this.service = service;
    }

    // Register device
    @PostMapping
    public ResponseEntity<Device> registerDevice(
            @RequestBody DeviceRequest request) {

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(service.registerDevice(request));
    }

    // Get all devices
    @GetMapping
    public ResponseEntity<List<Device>> getAllDevices() {
        return ResponseEntity.ok(service.getAllDevices());
    }

    // Get device by ID
    @GetMapping("/{id}")
    public ResponseEntity<Device> getDevice(@PathVariable Long id) {
        return ResponseEntity.ok(service.getDeviceById(id));
    }

    // Update device
    @PutMapping("/{id}")
    public ResponseEntity<Device> updateDevice(
            @PathVariable Long id,
            @RequestBody DeviceRequest request) {

        return ResponseEntity.ok(service.updateDevice(id, request));
    }

    // Delete device
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteDevice(@PathVariable Long id) {

        service.deleteDevice(id);

        return ResponseEntity.noContent().build();
    }
}
