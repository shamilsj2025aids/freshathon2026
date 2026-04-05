import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Float, Sparkles, Stars, useTexture } from '@react-three/drei';
import { Suspense, useEffect, useMemo, useRef } from 'react';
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

const planetDefinitions: Record<PlanetKey, PlanetDefinition> = {
  entry: {
    key: 'entry',
    title: 'Sun',
    subtitle: 'Auth',
    position: [0, 0.08, 0],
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
    position: [-3.3, -1.18, 0.92],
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
    position: [2.58, 1.14, 0.28],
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
    position: [3.72, -1.52, -0.68],
    size: 0.76,
    accent: '#ff8a67',
    secondary: '#ff5f6d',
    tilt: [0.18, 0.54, 0.02],
    labelLift: 0.58,
  },
};

const stageConfig: Record<PlanetCameraMode, CameraStage> = {
  overview: {
    position: [0, 2.5, 14.0],
    target: [0, 0, 0],
  },
  entry: {
    position: [0, 0.45, 8.8],
    target: planetDefinitions.entry.position,
  },
  cockpit: {
    position: [-1.18, -0.1, 6.65],
    target: planetDefinitions.cockpit.position,
  },
  analytics: {
    position: [3.84, 1.54, 5.86],
    target: planetDefinitions.analytics.position,
  },
  intelligence: {
    position: [4.92, -0.7, 5.42],
    target: planetDefinitions.intelligence.position,
  },
};

const solarTexturePaths = {
  sun: '/textures/solar/sun.jpg',
  earth: '/textures/solar/earth_day.jpg',
  earthClouds: '/textures/solar/earth_clouds.jpg',
  mercury: '/textures/solar/mercury.jpg',
  mars: '/textures/solar/mars.jpg',
  stars: '/textures/solar/stars_milky_way.jpg',
} as const;

useTexture.preload(solarTexturePaths.sun);
useTexture.preload(solarTexturePaths.earth);
useTexture.preload(solarTexturePaths.earthClouds);
useTexture.preload(solarTexturePaths.mercury);
useTexture.preload(solarTexturePaths.mars);
useTexture.preload(solarTexturePaths.stars);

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
  const [sun, earth, earthClouds, mercury, mars, stars] = useTexture([
    solarTexturePaths.sun,
    solarTexturePaths.earth,
    solarTexturePaths.earthClouds,
    solarTexturePaths.mercury,
    solarTexturePaths.mars,
    solarTexturePaths.stars,
  ]);

  return useMemo(() => {
    [sun, earth, earthClouds, mercury, mars, stars].forEach((texture) => {
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 8;
    });

    return {
      sun,
      earth,
      earthClouds,
      mercury,
      mars,
      stars,
    };
  }, [earth, earthClouds, mars, mercury, stars, sun]);
};

const CameraDirector = ({ mode }: { mode: FutureShellMode }) => {
  const { camera } = useThree();
  const targetLook = useMemo(() => new THREE.Vector3(), []);
  const targetPosition = useMemo(() => new THREE.Vector3(), []);
  const desiredLook = useMemo(() => new THREE.Vector3(), []);
  const overviewPosition = useMemo(() => new THREE.Vector3(...stageConfig.overview.position), []);
  const activeModeRef = useRef<PlanetCameraMode>('overview');
  const targetPlanetRef = useRef<FutureShellMode>('cockpit');
  const phaseRef = useRef<0 | 1>(1);

  useFrame(() => {
    const planetWindow = window as Window & {
      __currentPlanetMode?: PlanetCameraMode;
    };

    const fallbackMode: PlanetCameraMode = mode === 'entry' ? 'overview' : mode;
    const requestedMode: PlanetCameraMode = mode === 'entry'
      ? 'overview'
      : (planetWindow.__currentPlanetMode ?? fallbackMode);

    if (activeModeRef.current !== requestedMode) {
      activeModeRef.current = requestedMode;

      if (requestedMode === 'overview') {
        phaseRef.current = 1;
      } else {
        targetPlanetRef.current = requestedMode;
        phaseRef.current = 0;
      }
    }

    let stage: CameraStage;
    let positionLerp = 0.05;

    if (requestedMode === 'overview') {
      stage = stageConfig.overview;
      positionLerp = 0.05;
    } else if (phaseRef.current === 0) {
      stage = stageConfig.overview;
      positionLerp = 0.03;

      if (camera.position.distanceTo(overviewPosition) < 0.8) {
        phaseRef.current = 1;
      }
    } else {
      stage = stageConfig[targetPlanetRef.current];
      positionLerp = 0.04;
    }

    targetPosition.set(...stage.position);
    desiredLook.set(...stage.target);
    camera.position.lerp(targetPosition, positionLerp);
    targetLook.lerp(desiredLook, 0.06);
    camera.lookAt(targetLook);
  });

  return null;
};

const OrbitLines = () => (
  <group rotation={[-Math.PI / 2, 0, 0]}>
    {[2.95, 3.6, 4.2].map((radius, index) => (
      <mesh key={radius} position={[0, 0.005 + index * 0.002, 0]}>
        <ringGeometry args={[radius - 0.01, radius + 0.01, 192]} />
        <meshBasicMaterial
          color={index === 0 ? '#d5cfca' : index === 1 ? '#67e8f9' : '#ff7d62'}
          transparent
          opacity={0.12}
          side={THREE.DoubleSide}
          toneMapped={false}
        />
      </mesh>
    ))}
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

const StarDome = ({ texture }: { texture: THREE.Texture }) => {
  const domeRef = useRef<THREE.Mesh>(null);

  useFrame((state) => {
    if (domeRef.current) {
      domeRef.current.rotation.y = state.clock.elapsedTime * 0.003;
    }
  });

  return (
    <mesh ref={domeRef}>
      <sphereGeometry args={[46, 64, 64]} />
      <meshBasicMaterial map={texture} side={THREE.BackSide} transparent opacity={0.64} toneMapped={false} />
    </mesh>
  );
};

const Planet = ({
  definition,
  texture,
  cloudTexture,
}: {
  definition: PlanetDefinition;
  texture: THREE.Texture;
  cloudTexture?: THREE.Texture;
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const meshRef = useRef<THREE.Mesh>(null);
  const cloudsRef = useRef<THREE.Mesh>(null);

  useFrame((state) => {
    if (groupRef.current) {
      groupRef.current.rotation.y = state.clock.elapsedTime * (0.08 + definition.size * 0.025);
    }
    if (meshRef.current) {
      meshRef.current.rotation.y += definition.key === 'analytics' ? 0.0018 : definition.key === 'entry' ? 0.0011 : 0.00145;
    }
    if (cloudsRef.current) {
      cloudsRef.current.rotation.y += 0.0019;
    }
  });

  return (
    <Float speed={1.2 + definition.size * 0.45} rotationIntensity={0.05} floatIntensity={0.18}>
      <group ref={groupRef} position={definition.position}>
        <mesh ref={meshRef} rotation={definition.tilt}>
          <sphereGeometry args={[definition.size, 64, 64]} />
          {definition.key === 'entry' ? (
            <meshBasicMaterial map={texture} toneMapped={false} />
          ) : (
            <meshPhysicalMaterial
              map={texture}
              color="#ffffff"
              emissive={new THREE.Color(definition.secondary)}
              emissiveIntensity={
                definition.key === 'cockpit' ? 0.06 : definition.key === 'intelligence' ? 0.11 : definition.key === 'analytics' ? 0.02 : 0
              }
              roughness={definition.key === 'cockpit' ? 0.72 : definition.key === 'intelligence' ? 0.9 : 0.98}
              metalness={definition.key === 'analytics' ? 0.03 : 0.01}
              clearcoat={definition.key === 'cockpit' ? 0.3 : 0.08}
              clearcoatRoughness={definition.key === 'cockpit' ? 0.3 : 0.75}
            />
          )}
        </mesh>

        {definition.key === 'cockpit' ? (
          <mesh scale={1.06} rotation={definition.tilt}>
            <sphereGeometry args={[definition.size, 64, 64]} />
            <meshBasicMaterial color="#4488ff" transparent opacity={0.12} side={THREE.BackSide} toneMapped={false} />
          </mesh>
        ) : null}

        {definition.key === 'analytics' ? (
          <mesh scale={1.06} rotation={definition.tilt}>
            <sphereGeometry args={[definition.size, 64, 64]} />
            <meshBasicMaterial color="#888888" transparent opacity={0.12} side={THREE.BackSide} toneMapped={false} />
          </mesh>
        ) : null}

        {definition.key === 'intelligence' ? (
          <mesh scale={1.06} rotation={definition.tilt}>
            <sphereGeometry args={[definition.size, 64, 64]} />
            <meshBasicMaterial color="#ff4422" transparent opacity={0.12} side={THREE.BackSide} toneMapped={false} />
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
          <AtmosphereRim radius={definition.size} color="#78bffb" scale={1.085} opacity={0.6} power={3.25} edge={0.76} />
        ) : null}

        {definition.key === 'intelligence' ? (
          <AtmosphereRim radius={definition.size} color="#ff7a59" scale={1.045} opacity={0.18} power={3.6} edge={0.71} />
        ) : null}

        {definition.key === 'analytics' ? (
          <AtmosphereRim radius={definition.size} color="#d5d5cf" scale={1.038} opacity={0.08} power={4.1} edge={0.67} />
        ) : null}

        {definition.key === 'entry' ? (
          <>
            <AtmosphereRim radius={definition.size} color="#ffbd61" scale={1.16} opacity={0.72} power={2.2} edge={0.94} />
            <AtmosphereRim radius={definition.size} color="#ff7f39" scale={1.28} opacity={0.38} power={2.1} edge={0.98} />
            <mesh scale={1.26}>
              <sphereGeometry args={[definition.size, 32, 32]} />
              <meshBasicMaterial color={definition.accent} transparent opacity={0.12} toneMapped={false} />
            </mesh>
            <mesh scale={1.44}>
              <sphereGeometry args={[definition.size, 32, 32]} />
              <meshBasicMaterial color={definition.secondary} transparent opacity={0.08} toneMapped={false} />
            </mesh>
          </>
        ) : null}

      </group>
    </Float>
  );
};

const SolarSystem = ({ mode }: { mode: FutureShellMode }) => {
  const textures = useSolarTextures();

  return (
    <>
      <StarDome texture={textures.stars} />
      <Planet definition={planetDefinitions.entry} texture={textures.sun} />
      <OrbitLines />
      <Planet definition={planetDefinitions.analytics} texture={textures.mercury} />
      <Planet
        definition={planetDefinitions.cockpit}
        texture={textures.earth}
        cloudTexture={textures.earthClouds}
      />
      <Planet definition={planetDefinitions.intelligence} texture={textures.mars} />
    </>
  );
};

const FutureSceneContents = ({ mode }: { mode: FutureShellMode }) => {
  const activePlanet = planetDefinitions[mode];

  return (
    <>
      <color attach="background" args={['#07070F']} />
      <fogExp2 attach="fog" args={['#07070F', 0.08]} />
      <ambientLight intensity={0.24} color="#8eb6ff" />
      <directionalLight position={[5.4, 4.6, 6]} intensity={1.02} color="#f8fbff" />
      <pointLight position={planetDefinitions.entry.position} intensity={6.4} color="#ffbf60" />
      <pointLight position={[planetDefinitions.entry.position[0] - 1.6, 1.8, 2.2]} intensity={2.9} color="#ff8d4d" />
      <pointLight position={activePlanet.position} intensity={1.15} color={activePlanet.accent} />

      <Stars radius={108} depth={42} count={3600} factor={4.8} saturation={0} fade speed={1.2} />
      <Sparkles
        count={mode === 'entry' ? 156 : 92}
        scale={[18, 12, 12]}
        size={2.6}
        speed={0.28}
        color={activePlanet.secondary}
      />

      <CameraDirector mode={mode} />
      <SolarSystem mode={mode} />
    </>
  );
};

export const FutureBackdropScene = ({ mode }: FutureBackdropSceneProps) => (
  <FutureBackdropSceneView mode={mode} />
);

const FutureBackdropSceneView = ({ mode }: FutureBackdropSceneProps) => {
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
      <Canvas
        dpr={[1, 1.5]}
        gl={{ alpha: true, antialias: true }}
        camera={{ position: stageConfig[mode].position, fov: 42, near: 0.1, far: 100 }}
      >
        <Suspense fallback={null}>
          <FutureSceneContents mode={mode} />
        </Suspense>
      </Canvas>
    </div>
  );
};

export default FutureBackdropScene;
