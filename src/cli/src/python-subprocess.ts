import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';

export interface PythonResult {
  success: boolean;
  stdout: string;
  stderr: string;
  exitCode: number | null;
}

export interface PythonOptions {
  timeout?: number;
  pythonPath?: string;
}

/**
 * Find Python executable path (supports venv)
 */
function findPythonEnv(rootDir: string): string {
  // Check for virtual environment
  const venvPaths = [
    path.join(rootDir, 'venv', 'bin', 'python3'),
    path.join(rootDir, 'venv', 'bin', 'python'),
    path.join(rootDir, '.venv', 'bin', 'python3'),
    path.join(rootDir, '.venv', 'bin', 'python'),
  ];

  for (const venvPath of venvPaths) {
    if (fs.existsSync(venvPath)) {
      return venvPath;
    }
  }

  // Check Windows venv
  const winVenvPaths = [
    path.join(rootDir, 'venv', 'Scripts', 'python.exe'),
    path.join(rootDir, '.venv', 'Scripts', 'python.exe'),
  ];

  for (const venvPath of winVenvPaths) {
    if (fs.existsSync(venvPath)) {
      return venvPath;
    }
  }

  return 'python';
}

/**
 * Check and install Python dependencies
 */
export async function checkDependencies(rootDir: string): Promise<void> {
  const pythonPath = findPythonEnv(rootDir);
  const requirementsPath = path.join(rootDir, 'requirements.txt');

  if (!fs.existsSync(requirementsPath)) {
    console.warn('requirements.txt not found, skipping dependency check');
    return;
  }

  return new Promise((resolve, reject) => {
    const proc = spawn(pythonPath, ['-m', 'pip', 'install', '-r', requirementsPath], {
      cwd: rootDir,
      shell: true,
    });

    proc.on('close', (code) => {
      if (code === 0) {
        resolve();
      } else {
        console.warn(`pip install exited with code ${code}, continuing anyway...`);
        resolve();
      }
    });

    proc.on('error', (err) => {
      console.warn(`pip install error: ${err.message}, continuing anyway...`);
      resolve();
    });
  });
}

/**
 * Run Python command and return stdout
 */
export async function runPythonCommand(
  args: string[],
  options: PythonOptions = {}
): Promise<PythonResult> {
  const rootDir = path.resolve(__dirname, '../../..');
  const pythonPath = options.pythonPath || findPythonEnv(rootDir);

  // Ensure PYTHONPATH includes the python source directory
  const pythonSrcDir = path.join(rootDir, 'src', 'python');
  const env = { ...process.env };
  if (env.PYTHONPATH) {
    env.PYTHONPATH = `${pythonSrcDir}${path.delimiter}${env.PYTHONPATH}`;
  } else {
    env.PYTHONPATH = pythonSrcDir;
  }

  const timeout = options.timeout || 120000;

  return new Promise((resolve) => {
    const proc = spawn(pythonPath, args, {
      cwd: rootDir,
      env,
      shell: true,
    });

    let stdout = '';
    let stderr = '';

    proc.stdout?.on('data', (data) => {
      stdout += data.toString();
    });

    proc.stderr?.on('data', (data) => {
      stderr += data.toString();
    });

    const timer = setTimeout(() => {
      proc.kill();
      resolve({
        success: false,
        stdout,
        stderr: stderr + `\nProcess timed out after ${timeout}ms`,
        exitCode: null,
      });
    }, timeout);

    proc.on('close', (code) => {
      clearTimeout(timer);
      resolve({
        success: code === 0,
        stdout,
        stderr,
        exitCode: code,
      });
    });

    proc.on('error', (err) => {
      clearTimeout(timer);
      resolve({
        success: false,
        stdout,
        stderr: err.message,
        exitCode: null,
      });
    });
  });
}

/**
 * Parse JSON output from Python stdout
 */
export function parseJsonOutput(stdout: string): any {
  // Try to find JSON by looking for known top-level keys
  // The report JSON always contains "total_patients" as the first key
  const totalPatientsMatch = stdout.indexOf('"total_patients"');
  if (totalPatientsMatch === -1) {
    throw new Error(`Failed to parse JSON output: "total_patients" not found`);
  }

  // Find the start of the JSON object (going backwards from total_patients to find the opening '{')
  const beforeTotalPatients = stdout.substring(0, totalPatientsMatch);
  const lastOpenBrace = beforeTotalPatients.lastIndexOf('{');
  if (lastOpenBrace === -1) {
    throw new Error(`Failed to parse JSON output: opening brace not found`);
  }

  // Extract JSON from the opening brace onwards
  const jsonStart = lastOpenBrace;
  const jsonStr = stdout.substring(jsonStart);

  try {
    return JSON.parse(jsonStr);
  } catch (e) {
    throw new Error(`Failed to parse JSON output: ${stdout.substring(0, 500)}`);
  }
}

/**
 * Handle stderr errors
 */
export function handleError(stderr: string): void {
  if (stderr && stderr.trim()) {
    console.error('Python stderr:');
    console.error(stderr);
  }
}
