package com.autonomousnetwork.backend.service;

import com.autonomousnetwork.backend.dto.DeviceRequest;
import com.autonomousnetwork.backend.entity.Device;
import com.autonomousnetwork.backend.repository.DeviceRepository;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@Service
public class DeviceService {

    private final DeviceRepository repository;

    public DeviceService(DeviceRepository repository) {
        this.repository = repository;
    }

    // Register device
    public Device registerDevice(DeviceRequest request) {

        if (repository.findByIpAddress(request.ipAddress()).isPresent()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "IP address already registered");
        }

        Device device = new Device();

        device.setDeviceName(request.deviceName());
        device.setIpAddress(request.ipAddress());
        device.setDeviceType(request.deviceType());
        device.setLocation(request.location());
        device.setStatus(
                request.status() == null ? "UNKNOWN" : request.status()
        );

        return repository.save(device);
    }

    // Get all devices
    public List<Device> getAllDevices() {
        return repository.findAll();
    }

    // Get device by ID
    public Device getDeviceById(Long id) {
        return repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Device not found"));
    }

    // Update device
    public Device updateDevice(Long id, DeviceRequest request) {

        Device device = getDeviceById(id);

        repository.findByIpAddress(request.ipAddress())
                .filter(existing -> !existing.getId().equals(id))
                .ifPresent(existing -> {
                    throw new ResponseStatusException(
                            HttpStatus.CONFLICT,
                            "IP address already registered");
                });

        device.setDeviceName(request.deviceName());
        device.setIpAddress(request.ipAddress());
        device.setDeviceType(request.deviceType());
        device.setLocation(request.location());
        device.setStatus(request.status());

        return repository.save(device);
    }

    // Delete device
    public void deleteDevice(Long id) {
        Device device = getDeviceById(id);
        repository.delete(device);
    }
}