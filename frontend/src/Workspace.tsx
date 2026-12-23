import {type User} from './services/api'
import {Button} from './components/ui/Button'
export default function Workspace({user,logout}:{user:User;logout:()=>Promise<void>}){return <main className="login"><section><h1>Safety operations</h1><p>Signed in as {user.login}</p><Button onClick={logout}>Sign out</Button></section></main>}
