import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Float, useTexture } from '@react-three/drei';
import { Component, Suspense, useEffect, useMemo, useRef, type ErrorInfo, type MutableRefObject, type ReactNode } from 'react';
import * as THREE from 'three';
import type { FutureShellMode } from './FutureShell';

type FutureBackdropSceneProps = {
  mode: FutureShellMode;
};

type PlanetKey = 'entry' | 'cockpit' | 'analytics' | 'intelligence';

type PlanetDefinition = {
  key: PlanetKey;
  title: string;
  subtitle: string;
  position: [number, number, number];
  size: number;
  accent: string;
  secondary: string;
  tilt: [number, number, number];
  labelLift: number;
};

type CameraStage = {
  position: [number, number, number];
  target: [number, number, number];
};

type PlanetCameraMode = FutureShellMode | 'overview';

const MERCURY_ORBIT_RADIUS = 4.5;
const EARTH_ORBIT_RADIUS = 7.0;
const MARS_ORBIT_RADIUS = 10.0;

const MERCURY_START_ANGLE = Math.PI * 0.8;
const EARTH_START_ANGLE = Math.PI * 0.3;
const MARS_START_ANGLE = Math.PI * 1.4;

const mercuryStartPosition: [number, number, number] = [
  Math.cos(MERCURY_START_ANGLE) * MERCURY_ORBIT_RADIUS,
  0,
  Math.sin(MERCURY_START_ANGLE) * MERCURY_ORBIT_RADIUS,
];

const earthStartPosition: [number, number, number] = [
  Math.cos(EARTH_START_ANGLE) * EARTH_ORBIT_RADIUS,
  0,
  Math.sin(EARTH_START_ANGLE) * EARTH_ORBIT_RADIUS,
];

const marsStartPosition: [number, number, number] = [
  Math.cos(MARS_START_ANGLE) * MARS_ORBIT_RADIUS,
  0,
  Math.sin(MARS_START_ANGLE) * MARS_ORBIT_RADIUS,
];

const planetDefinitions: Record<PlanetKey, PlanetDefinition> = {
  entry: {
    key: 'entry',
    title: 'Sun',
    subtitle: 'Auth',
    position: [0, 0, 0],
    size: 1.58,
    accent: '#ffca64',
    secondary: '#ff8d4d',
    tilt: [0.08, 0.2, 0],
    labelLift: 0.82,
  },
  cockpit: {
    key: 'cockpit',
    title: 'Earth',
    subtitle: 'ML Engine',
    position: earthStartPosition,
    size: 0.92,
    accent: '#62b8ff',
    secondary: '#7cffb2',
    tilt: [0.38, -0.85, 0.12],
    labelLift: 0.64,
  },
  analytics: {
    key: 'analytics',
    title: 'Mercury',
    subtitle: 'Graph Room',
    position: mercuryStartPosition,
    size: 0.54,
    accent: '#d8d8d8',
    secondary: '#b1946a',
    tilt: [0.1, -0.3, 0.04],
    labelLift: 0.5,
  },
  intelligence: {
    key: 'intelligence',
    title: 'Mars',
    subtitle: 'AI Room',
    position: marsStartPosition,
    size: 0.76,
    accent: '#ff8a67',
    secondary: '#ff5f6d',
    tilt: [0.18, 0.54, 0.02],
    labelLift: 0.58,
  },
};

const stageConfig: Record<PlanetCameraMode, CameraStage> = {
  overview: {
    position: [0, 12, 18],
    target: [0, 0, 0],
  },
  entry: {
    position: [0, 12, 18],
    target: [0, 0, 0],
  },
  cockpit: {
    position: [earthStartPosition[0], earthStartPosition[1] + 2, earthStartPosition[2] + 5],
    target: earthStartPosition,
  },
  analytics: {
    position: [mercuryStartPosition[0], mercuryStartPosition[1] + 2, mercuryStartPosition[2] + 4],
    target: mercuryStartPosition,
  },
  intelligence: {
    position: [marsStartPosition[0], marsStartPosition[1] + 2, marsStartPosition[2] + 6],
    target: marsStartPosition,
  },
};

const solarTexturePaths = {
  sun: '/textures/solar/sun.jpg',
  earth: '/textures/solar/earth_day.jpg',
  earthClouds: '/textures/solar/earth_clouds.jpg',
  mercury: '/textures/solar/mercury.jpg',
  mars: '/textures/solar/mars.jpg',
} as const;

useTexture.preload(solarTexturePaths.sun);
useTexture.preload(solarTexturePaths.earth);
useTexture.preload(solarTexturePaths.earthClouds);
useTexture.preload(solarTexturePaths.mercury);
useTexture.preload(solarTexturePaths.mars);

const atmosphereVertexShader = `
  varying float vIntensity;
  uniform float c;
  uniform float p;

  void main() {
    vec3 vNormal = normalize(normalMatrix * normal);
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    vec3 viewVector = normalize(-mvPosition.xyz);
    vIntensity = pow(max(c - dot(vNormal, viewVector), 0.0), p);
    gl_Position = projectionMatrix * mvPosition;
  }
`;

const atmosphereFragmentShader = `
  uniform vec3 glowColor;
  uniform float opacity;
  varying float vIntensity;

  void main() {
    gl_FragColor = vec4(glowColor, vIntensity * opacity);
  }
`;

const useSolarTextures = () => {
  const [sun, earth, earthClouds, mercury, mars] = useTexture([
    solarTexturePaths.sun,
    solarTexturePaths.earth,
    solarTexturePaths.earthClouds,
    solarTexturePaths.mercury,
    solarTexturePaths.mars,
  ]);

  return useMemo(() => {
    [sun, earth, earthClouds, mercury, mars].forEach((texture) => {
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 8;
    });

    return {
      sun,
      earth,
      earthClouds,
      mercury,
      mars,
    };
  }, [earth, earthClouds, mars, mercury, sun]);
};

const CameraDirector = ({
  mode,
  earthPosition,
  mercuryPosition,
  marsPosition,
}: {
  mode: FutureShellMode;
  earthPosition: MutableRefObject<THREE.Vector3>;
  mercuryPosition: MutableRefObject<THREE.Vector3>;
  marsPosition: MutableRefObject<THREE.Vector3>;
}) => {
  const { camera } = useThree();
  const targetLook = useMemo(() => new THREE.Vector3(), []);
  const targetPosition = useMemo(() => new THREE.Vector3(), []);
  const desiredLook = useMemo(() => new THREE.Vector3(), []);
  const firstRender = useRef(true);
  const overviewPosition = useMemo(() => new THREE.Vector3(0, 12, 18), []);
  const overviewTarget = useMemo(() => new THREE.Vector3(0, 0, 0), []);
  const earthOffset = useMemo(() => new THREE.Vector3(0, 2, 5), []);
  const mercuryOffset = useMemo(() => new THREE.Vector3(0, 2, 4), []);
  const marsOffset = useMemo(() => new THREE.Vector3(0, 2, 6), []);

  const getTargets = (currentMode: FutureShellMode) => {
    if (currentMode === 'entry') {
      return {
        position: overviewPosition,
        lookAt: overviewTarget,
      };
    }

    if (currentMode === 'cockpit') {
      return {
        position: earthPosition.current.clone().add(earthOffset),
        lookAt: earthPosition.current,
      };
    }

    if (currentMode === 'analytics') {
      return {
        position: mercuryPosition.current.clone().add(mercuryOffset),
        lookAt: mercuryPosition.current,
      };
    }

    return {
      position: marsPosition.current.clone().add(marsOffset),
      lookAt: marsPosition.current,
    };
  };

  useEffect(() => {
    const { position, lookAt } = getTargets(mode);
    camera.position.copy(position);
    targetPosition.copy(position);
    desiredLook.copy(lookAt);
    targetLook.copy(lookAt);
    camera.lookAt(lookAt);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useFrame(() => {
    if (firstRender.current) {
      firstRender.current = false;
      const stage = stageConfig[mode];
      camera.position.set(stage.position[0], stage.position[1], stage.position[2]);
      targetPosition.set(stage.position[0], stage.position[1], stage.position[2]);
      return;
    }

    let positionLerp = 0.035;

    if (mode === 'entry') {
      targetPosition.copy(overviewPosition);
      desiredLook.copy(overviewTarget);
    } else if (mode === 'cockpit') {
      targetPosition.copy(earthPosition.current).add(earthOffset);
      desiredLook.copy(earthPosition.current);
    } else if (mode === 'analytics') {
      targetPosition.copy(mercuryPosition.current).add(mercuryOffset);
      desiredLook.copy(mercuryPosition.current);
    } else {
      targetPosition.copy(marsPosition.current).add(marsOffset);
      desiredLook.copy(marsPosition.current);
    }

    camera.position.lerp(targetPosition, positionLerp);
    targetLook.lerp(desiredLook, positionLerp);
    camera.lookAt(targetLook);
  });

  return null;
};

const buildSpherePositions = (count: number, minRadius: number, maxRadius: number) => {
  const positions = new Float32Array(count * 3);

  for (let i = 0; i < count; i += 1) {
    const phi = Math.random() * Math.PI * 2;
    const theta = Math.acos(2 * Math.random() - 1);
    const radius = minRadius + Math.random() * (maxRadius - minRadius);

    const sinTheta = Math.sin(theta);
    positions[i * 3] = radius * sinTheta * Math.cos(phi);
    positions[i * 3 + 1] = radius * Math.cos(theta);
    positions[i * 3 + 2] = radius * sinTheta * Math.sin(phi);
  }

  return positions;
};

const buildMilkyWayPositions = (count: number, minRadius: number, maxRadius: number) => {
  const positions = new Float32Array(count * 3);

  for (let i = 0; i < count; i += 1) {
    const angle = Math.random() * Math.PI * 2;
    const radius = minRadius + Math.random() * (maxRadius - minRadius);
    positions[i * 3] = Math.cos(angle) * radius;
    positions[i * 3 + 1] = (Math.random() - 0.5) * 12;
    positions[i * 3 + 2] = Math.sin(angle) * radius;
  }

  return positions;
};

const buildOrbitPoints = (radius: number, segments = 128) =>
  Array.from({ length: segments + 1 }, (_, index) => {
    const angle = (index / segments) * Math.PI * 2;
    return new THREE.Vector3(Math.cos(angle) * radius, 0, Math.sin(angle) * radius);
  });

const buildRandomArray = (count: number, seed: () => number) => {
  const values = new Float32Array(count);
  for (let i = 0; i < count; i += 1) {
    values[i] = seed();
  }
  return values;
};

const starVertexShader = `
  attribute float size;

  void main() {
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = size * (300.0 / -mvPosition.z);
    gl_Position = projectionMatrix * mvPosition;
  }
`;

const starFragmentShader = `
  uniform vec3 color;
  uniform float opacity;

  void main() {
    float d = length(gl_PointCoord - vec2(0.5));
    if (d > 0.5) discard;
    float alpha = 1.0 - smoothstep(0.3, 0.5, d);
    gl_FragColor = vec4(color, alpha * opacity);
  }
`;

const Starfield = () => {
  const groupRef = useRef<THREE.Group>(null);
  const distantSizeRef = useRef<THREE.BufferAttribute | null>(null);
  const midSizeRef = useRef<THREE.BufferAttribute | null>(null);
  const brightSizeRef = useRef<THREE.BufferAttribute | null>(null);

  const distantStars = useMemo(() => buildSpherePositions(6000, 100, 150), []);
  const midStars = useMemo(() => buildSpherePositions(2500, 80, 100), []);
  const brightStars = useMemo(() => buildSpherePositions(800, 60, 80), []);
  const milkyWay = useMemo(() => buildMilkyWayPositions(4000, 70, 130), []);

  const distantPhases = useMemo(() => buildRandomArray(6000, () => Math.random() * Math.PI * 2), []);
  const distantSpeeds = useMemo(() => buildRandomArray(6000, () => 0.3 + Math.random() * 1.2), []);
  const midPhases = useMemo(() => buildRandomArray(2500, () => Math.random() * Math.PI * 2), []);
  const midSpeeds = useMemo(() => buildRandomArray(2500, () => 0.3 + Math.random() * 1.2), []);
  const brightPhases = useMemo(() => buildRandomArray(800, () => Math.random() * Math.PI * 2), []);
  const brightSpeeds = useMemo(() => buildRandomArray(800, () => 0.3 + Math.random() * 1.2), []);

  const distantSizes = useMemo(() => buildRandomArray(6000, () => 0.032), []);
  const midSizes = useMemo(() => buildRandomArray(2500, () => 0.05), []);
  const brightSizes = useMemo(() => buildRandomArray(800, () => 0.065), []);

  const distantMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          color: { value: new THREE.Color('#FFFFFF') },
          opacity: { value: 0.5 },
        },
        vertexShader: starVertexShader,
        fragmentShader: starFragmentShader,
        transparent: true,
        depthWrite: false,
      }),
    [],
  );

  const midMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          color: { value: new THREE.Color('#E8F0FF') },
          opacity: { value: 0.75 },
        },
        vertexShader: starVertexShader,
        fragmentShader: starFragmentShader,
        transparent: true,
        depthWrite: false,
      }),
    [],
  );

  const brightMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          color: { value: new THREE.Color('#FFFFFF') },
          opacity: { value: 1 },
        },
        vertexShader: starVertexShader,
        fragmentShader: starFragmentShader,
        transparent: true,
        depthWrite: false,
      }),
    [],
  );

  useFrame((state) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += 0.000035;
    }

    const time = state.clock.getElapsedTime();

    for (let i = 0; i < distantSizes.length; i += 1) {
      distantSizes[i] = 0.032 + Math.sin(time * 0.2 * distantSpeeds[i] + distantPhases[i]) * 0.005;
    }

    for (let i = 0; i < midSizes.length; i += 1) {
      midSizes[i] = 0.05 + Math.sin(time * 0.2 * midSpeeds[i] + midPhases[i]) * 0.005;
    }

    for (let i = 0; i < brightSizes.length; i += 1) {
      brightSizes[i] = 0.065 + Math.sin(time * brightSpeeds[i] + brightPhases[i]) * 0.03;
    }

    if (distantSizeRef.current) {
      distantSizeRef.current.needsUpdate = true;
    }
    if (midSizeRef.current) {
      midSizeRef.current.needsUpdate = true;
    }
    if (brightSizeRef.current) {
      brightSizeRef.current.needsUpdate = true;
    }
  });

  return (
    <group ref={groupRef}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={distantStars.length / 3} array={distantStars} itemSize={3} />
          <bufferAttribute ref={distantSizeRef} attach="attributes-size" count={distantSizes.length} array={distantSizes} itemSize={1} />
        </bufferGeometry>
        <primitive object={distantMaterial} attach="material" />
      </points>

      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={midStars.length / 3} array={midStars} itemSize={3} />
          <bufferAttribute ref={midSizeRef} attach="attributes-size" count={midSizes.length} array={midSizes} itemSize={1} />
        </bufferGeometry>
        <primitive object={midMaterial} attach="material" />
      </points>

      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={brightStars.length / 3} array={brightStars} itemSize={3} />
          <bufferAttribute ref={brightSizeRef} attach="attributes-size" count={brightSizes.length} array={brightSizes} itemSize={1} />
        </bufferGeometry>
        <primitive object={brightMaterial} attach="material" />
      </points>

      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={milkyWay.length / 3} array={milkyWay} itemSize={3} />
        </bufferGeometry>
        <pointsMaterial color="#8899CC" size={0.024} opacity={0.28} transparent depthWrite={false} />
      </points>
    </group>
  );
};

const OrbitRing = ({ radius }: { radius: number }) => {
  const lineRef = useRef<THREE.Line>(null);
  const points = useMemo(() => buildOrbitPoints(radius), [radius]);
  const geometry = useMemo(() => new THREE.BufferGeometry().setFromPoints(points), [points]);

  useEffect(() => {
    lineRef.current?.computeLineDistances();
  }, [geometry]);

  return (
    <line ref={lineRef} geometry={geometry}>
      <lineDashedMaterial
        color="#FFFFFF"
        opacity={0.18}
        transparent
        dashSize={0.25}
        gapSize={0.15}
        linewidth={1}
      />
    </line>
  );
};

const OrbitLines = () => (
  <group>
    <OrbitRing radius={MERCURY_ORBIT_RADIUS} />
    <OrbitRing radius={EARTH_ORBIT_RADIUS} />
    <OrbitRing radius={MARS_ORBIT_RADIUS} />
  </group>
);

const AtmosphereRim = ({
  radius,
  color,
  scale = 1.06,
  opacity = 0.4,
  power = 3.4,
  edge = 0.68,
}: {
  radius: number;
  color: string;
  scale?: number;
  opacity?: number;
  power?: number;
  edge?: number;
}) => {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          c: { value: edge },
          p: { value: power },
          glowColor: { value: new THREE.Color(color) },
          opacity: { value: opacity },
        },
        vertexShader: atmosphereVertexShader,
        fragmentShader: atmosphereFragmentShader,
        side: THREE.BackSide,
        blending: THREE.AdditiveBlending,
        transparent: true,
        depthWrite: false,
      }),
    [color, edge, opacity, power],
  );

  return (
    <mesh scale={scale}>
      <sphereGeometry args={[radius, 64, 64]} />
      <primitive object={material} attach="material" />
    </mesh>
  );
};

const Planet = ({
  definition,
  texture,
  cloudTexture,
  active,
  positionRef,
}: {
  definition: PlanetDefinition;
  texture: THREE.Texture;
  cloudTexture?: THREE.Texture;
  active: boolean;
  positionRef?: MutableRefObject<THREE.Vector3>;
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const meshRef = useRef<THREE.Mesh>(null);
  const cloudsRef = useRef<THREE.Mesh>(null);
  const lightRef = useRef<THREE.PointLight>(null);
  const sunBoostLightRef = useRef<THREE.PointLight>(null);
  const overlayMaterialRef = useRef<THREE.MeshBasicMaterial>(null);
  const haloMaterialRef = useRef<THREE.MeshBasicMaterial>(null);

  const baseLightConfig = useMemo(() => {
    if (definition.key === 'entry') {
      return { color: '#FF9944', intensity: 2.5, distance: 25 };
    }

    if (definition.key === 'cockpit') {
      return { color: '#44AAFF', intensity: 1.5, distance: 6 };
    }

    if (definition.key === 'analytics') {
      return { color: '#AACCFF', intensity: 1.2, distance: 5 };
    }

    if (definition.key === 'intelligence') {
      return { color: '#FF6644', intensity: 1.5, distance: 6 };
    }

    return { color: '#FFFFFF', intensity: 0, distance: 0 };
  }, [definition.key]);

  const haloColor = useMemo(() => {
    if (definition.key === 'entry') {
      return '#FF8800';
    }
    if (definition.key === 'cockpit') {
      return '#4488FF';
    }
    if (definition.key === 'analytics') {
      return '#AAAAAA';
    }
    if (definition.key === 'intelligence') {
      return '#FF4422';
    }
    return '#FFFFFF';
  }, [definition.key]);

  useFrame((state) => {
    if (groupRef.current && positionRef) {
      groupRef.current.position.copy(positionRef.current);
    }
    if (meshRef.current) {
      meshRef.current.rotation.y += 0.001;
    }
    if (cloudsRef.current) {
      cloudsRef.current.rotation.y += 0.0019;
    }

    if (lightRef.current && definition.key !== 'entry') {
      const targetIntensity = active ? baseLightConfig.intensity : 0;
      lightRef.current.intensity = THREE.MathUtils.lerp(lightRef.current.intensity, targetIntensity, 0.03);
    }

    if (sunBoostLightRef.current && definition.key === 'entry') {
      const targetIntensity = active ? 4 : 0;
      sunBoostLightRef.current.intensity = THREE.MathUtils.lerp(sunBoostLightRef.current.intensity, targetIntensity, 0.04);
    }

    if (overlayMaterialRef.current && definition.key !== 'entry') {
      const targetOpacity = active ? 0 : 0.5;
      overlayMaterialRef.current.opacity = THREE.MathUtils.lerp(overlayMaterialRef.current.opacity, targetOpacity, 0.04);
    }

    if (haloMaterialRef.current) {
      const targetOpacity = active ? 0.22 : 0;
      haloMaterialRef.current.opacity = THREE.MathUtils.lerp(haloMaterialRef.current.opacity, targetOpacity, 0.04);
    }
  });

  return (
    <Float speed={1.2 + definition.size * 0.45} rotationIntensity={0.05} floatIntensity={0.18}>
      <group ref={groupRef} position={definition.position}>
        <mesh ref={meshRef} rotation={definition.tilt}>
          <sphereGeometry args={[definition.size, 64, 64]} />
          {definition.key === 'entry' ? (
            <meshBasicMaterial
              map={texture}
              toneMapped={false}
              transparent
              opacity={active ? 1 : 0.7}
            />
          ) : (
            <meshPhysicalMaterial
              map={texture}
              color="#ffffff"
              emissive={new THREE.Color('#000000')}
              emissiveIntensity={0}
              roughness={definition.key === 'cockpit' ? 0.72 : definition.key === 'intelligence' ? 0.9 : 0.98}
              metalness={definition.key === 'analytics' ? 0.03 : 0.01}
              clearcoat={definition.key === 'cockpit' ? 0.3 : 0.08}
              clearcoatRoughness={definition.key === 'cockpit' ? 0.3 : 0.75}
            />
          )}
        </mesh>

        <mesh scale={1.15} rotation={definition.tilt}>
          <sphereGeometry args={[definition.size, 64, 64]} />
          <meshBasicMaterial
            ref={haloMaterialRef}
            color={haloColor}
            transparent
            opacity={active ? 0.22 : 0}
            depthWrite={false}
            side={THREE.BackSide}
          />
        </mesh>

        {definition.key !== 'entry' ? (
          <mesh scale={1.001} rotation={definition.tilt}>
            <sphereGeometry args={[definition.size, 64, 64]} />
            <meshBasicMaterial
              ref={overlayMaterialRef}
              color="#000000"
              transparent
              opacity={active ? 0 : 0.5}
              depthWrite={false}
              side={THREE.FrontSide}
            />
          </mesh>
        ) : null}

        {definition.key === 'cockpit' && cloudTexture ? (
          <mesh ref={cloudsRef} scale={1.014} rotation={definition.tilt}>
            <sphereGeometry args={[definition.size, 64, 64]} />
            <meshStandardMaterial
              color="#f5fbff"
              map={cloudTexture}
              transparent
              opacity={0.2}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
        ) : null}

        {definition.key === 'cockpit' ? (
          <AtmosphereRim radius={definition.size} color="#78bffb" scale={1.085} opacity={active ? 0.25 : 0.04} power={3.25} edge={0.76} />
        ) : null}

        {definition.key === 'intelligence' ? (
          <AtmosphereRim radius={definition.size} color="#ff7a59" scale={1.045} opacity={active ? 0.25 : 0.04} power={3.6} edge={0.71} />
        ) : null}

        {definition.key === 'analytics' ? (
          <AtmosphereRim radius={definition.size} color="#d5d5cf" scale={1.038} opacity={active ? 0.25 : 0.04} power={4.1} edge={0.67} />
        ) : null}

        {definition.key === 'entry' ? (
          <>
            <pointLight position={[0, 0, 0]} color={baseLightConfig.color} intensity={baseLightConfig.intensity} distance={baseLightConfig.distance} />
            <pointLight ref={sunBoostLightRef} position={[0, 0, 0]} color={baseLightConfig.color} intensity={active ? 4 : 0} distance={baseLightConfig.distance} />
          </>
        ) : (
          <pointLight ref={lightRef} position={[0, 0, 0]} color={baseLightConfig.color} intensity={active ? baseLightConfig.intensity : 0} distance={baseLightConfig.distance} />
        )}

      </group>
    </Float>
  );
};

const SolarSystem = ({ mode }: { mode: FutureShellMode }) => {
  const textures = useSolarTextures();
  const activeKey: PlanetKey = mode === 'entry' ? 'entry' : mode;
  const earthPosition = useRef(new THREE.Vector3(...earthStartPosition));
  const mercuryPosition = useRef(new THREE.Vector3(...mercuryStartPosition));
  const marsPosition = useRef(new THREE.Vector3(...marsStartPosition));
  const earthAngle = useRef(EARTH_START_ANGLE);
  const mercuryAngle = useRef(MERCURY_START_ANGLE);
  const marsAngle = useRef(MARS_START_ANGLE);

  useFrame(() => {
    if (mode !== 'cockpit') {
      earthAngle.current += 0.0008;
    }
    if (mode !== 'analytics') {
      mercuryAngle.current += 0.0015;
    }
    if (mode !== 'intelligence') {
      marsAngle.current += 0.0005;
    }

    earthPosition.current.set(
      Math.cos(earthAngle.current) * EARTH_ORBIT_RADIUS,
      0,
      Math.sin(earthAngle.current) * EARTH_ORBIT_RADIUS,
    );
    mercuryPosition.current.set(
      Math.cos(mercuryAngle.current) * MERCURY_ORBIT_RADIUS,
      0,
      Math.sin(mercuryAngle.current) * MERCURY_ORBIT_RADIUS,
    );
    marsPosition.current.set(
      Math.cos(marsAngle.current) * MARS_ORBIT_RADIUS,
      0,
      Math.sin(marsAngle.current) * MARS_ORBIT_RADIUS,
    );
  });

  return (
    <>
      <Planet definition={planetDefinitions.entry} texture={textures.sun} active={activeKey === 'entry'} />
      <Planet
        definition={planetDefinitions.analytics}
        texture={textures.mercury}
        active={activeKey === 'analytics'}
        positionRef={mercuryPosition}
      />
      <Planet
        definition={planetDefinitions.cockpit}
        texture={textures.earth}
        cloudTexture={textures.earthClouds}
        active={activeKey === 'cockpit'}
        positionRef={earthPosition}
      />
      <Planet
        definition={planetDefinitions.intelligence}
        texture={textures.mars}
        active={activeKey === 'intelligence'}
        positionRef={marsPosition}
      />
      <CameraDirector
        mode={mode}
        earthPosition={earthPosition}
        mercuryPosition={mercuryPosition}
        marsPosition={marsPosition}
      />
    </>
  );
};

const FutureSceneContents = ({ mode }: { mode: FutureShellMode }) => {
  return (
    <>
      <color attach="background" args={['#000000']} />
      <ambientLight intensity={0.24} color="#8eb6ff" />
      <directionalLight position={[5.4, 4.6, 6]} intensity={1.02} color="#f8fbff" />

      <Starfield />
      <OrbitLines />
      <SolarSystem mode={mode} />
    </>
  );
};

type SceneErrorBoundaryState = {
  hasError: boolean;
};

class SceneErrorBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, SceneErrorBoundaryState> {
  state: SceneErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): SceneErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('WebGL error:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

const WebGLFallback = () => (
  <div
    style={{
      position: 'absolute',
      inset: 0,
      background:
        'radial-gradient(circle at 20% 20%, rgba(255,255,255,0.1) 0, transparent 35%), radial-gradient(circle at 80% 10%, rgba(130,160,255,0.12) 0, transparent 38%), linear-gradient(180deg, #030309 0%, #070714 100%)',
    }}
  />
);

export const FutureBackdropScene = ({ mode }: FutureBackdropSceneProps) => (
  <FutureBackdropSceneView mode={mode} />
);

const FutureBackdropSceneView = ({ mode }: FutureBackdropSceneProps) => {
  const canvasErrorProps: any = {
    onError: (e: unknown) => console.error('WebGL error:', e),
  };

  useEffect(() => {
    const planetWindow = window as Window & {
      __setPlanetMode?: (nextMode: PlanetCameraMode) => void;
      __currentPlanetMode?: PlanetCameraMode;
      __planetTransitioning?: boolean;
    };

    planetWindow.__setPlanetMode = (nextMode: PlanetCameraMode) => {
      planetWindow.__currentPlanetMode = nextMode;
    };

    if (mode === 'entry') {
      planetWindow.__currentPlanetMode = 'overview';
      return;
    }

    if (!planetWindow.__planetTransitioning) {
      planetWindow.__currentPlanetMode = mode;
    }
  }, [mode]);

  return (
    <div className="future-shell__canvas" aria-hidden="true">
      <SceneErrorBoundary fallback={<WebGLFallback />}>
        <Canvas
          {...canvasErrorProps}
          dpr={[1, 1.5]}
          gl={{
            powerPreference: 'high-performance',
            antialias: true,
            preserveDrawingBuffer: false,
          }}
          camera={{ position: stageConfig[mode].position, fov: 42, near: 0.1, far: 100 }}
          style={{ background: '#000000' }}
        >
          <Suspense fallback={null}>
            <FutureSceneContents mode={mode} />
          </Suspense>
        </Canvas>
      </SceneErrorBoundary>
    </div>
  );
};

export default FutureBackdropScene;
